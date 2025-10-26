from enum import Enum
from pymongo import DESCENDING, ASCENDING
from datetime import datetime
from json import dumps as json_dumps
from pydantic import Field, PrivateAttr, ValidationError, model_validator
from typing import Any, Dict, List, Optional, Tuple, Union
from asyncio import gather as asyncio_gather

from ....enums.common import SortingOrder
from ....db.repository import Repository
from ....core.logging import get_logger
from ....core.base import (
    UniqueId,
    Timestamp,
    BasePaginatedItem,
    BaseCommandHandler,
    PaginationToken,
)
from ....core.cache import ICacheStore, ICacheKeyService
from ....core.utils import (
    datetime_now,
    build_cursor_paging,
    json_default,
    parse_enum,
    parse_bool,
    parse_datetime,
    parse_int,
)
from ....models.user import User
from ....models.language import Language
from ....models.countrystate import CountryState
from ....models.politicalparty import PoliticalParty
from ....models.category import Category, CategoryExtendedAttribute
from ....models.poster import (
    Poster,
    PosterType,
    PosterVideoStreamType,
    PosterVideoStreamQuality,
    PosterVideoStream,
    PosterExtendedAttribute,
    PosterComponent,
    PosterElement,
    PosterCategoryMap,
)
from ....models.politicalparty import PoliticalParty, PoliticalPartyPoster
from ....schemas.base import SortingModel
from ....schemas.responses import (
    BaseResponse,
    PaginatedResponse,
    PaginatedTokenPageInfo,
)
from ....schemas.commands import PaginatedTokenCommand, BaseCommand
from ....schemas.responses import PaginatedResponse, PaginatedTokenPageInfo


class _DependencyType(Enum):
    NONE = 0
    CATEGORY = 1
    PARTY = 2


_LOGGER = get_logger(__name__)
_ALLOWED_SORTING_COLUMN_TYPES = ["createdAt", "publishedAt"]
_SORTING_COLUMN_MAPS = {
    "createdAt": {
        _DependencyType.NONE: Poster.Fields.CREATED_AT,
        _DependencyType.CATEGORY: PosterCategoryMap.Fields.CREATED_AT,
        _DependencyType.PARTY: PoliticalPartyPoster.Fields.CREATED_AT,
    },
    "publishedAt": {
        _DependencyType.NONE: Poster.Fields.PUBLISHED_AT,
        _DependencyType.CATEGORY: PosterCategoryMap.Fields.PUBLISHED_AT,
        _DependencyType.PARTY: PoliticalPartyPoster.Fields.PUBLISHED_AT,
    },
}

# region Request


class PaginatedPostersCommand(PaginatedTokenCommand):
    """
    A paginated query model for retrieving posters with advanced filtering options.

    Features:
      - Token-based pagination with sliding cache key support.
      - Cache-aware with configurable TTL for query optimization.
      - Filtering options include:
          * Active status (`active`)
          * Poster types (`poster_types`)
          * Languages (`language_ids`)
          * Published date range (`published_from`, `published_to`)
          * Created date range (`created_from`, `created_to`)
          * Party (`party_id`)
          * State (`state_id`)
          * Category (`category_id`)
    """

    _dtnow: datetime = PrivateAttr(default_factory=datetime_now)

    active: Optional[bool] = Field(
        default=None, description="Whether to filter posters by active status."
    )
    poster_type: Optional[PosterType] = Field(
        default=None,
        description="List of poster type IDs to filter posters.",
        alias="posterType",
    )
    language_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of language IDs to filter posters.",
        alias="languageIds",
    )
    published_from: Optional[Timestamp] = Field(
        default=None,
        description="Start timestamp (inclusive) to filter posters published from.",
        alias="publishedFrom",
    )
    published_to: Optional[Timestamp] = Field(
        default=None,
        description="End timestamp (inclusive) to filter posters published until.",
        alias="publisheTo",
    )
    created_from: Optional[Timestamp] = Field(
        default=None,
        description="Start timestamp (inclusive) to filter posters created from.",
        alias="createdFrom",
    )
    created_to: Optional[Timestamp] = Field(
        default=None,
        description="End timestamp (inclusive) to filter posters created until.",
        alias="createdTo",
    )
    political: bool = Field(default=False, description="")
    party_id: Optional[UniqueId] = Field(
        default=None, description="Party ID to filter posters.", alias="partyId"
    )
    state_id: Optional[UniqueId] = Field(
        default=None,
        description="List of state IDs to filter posters.",
        alias="stateId",
    )
    category_id: Optional[UniqueId] = Field(
        default=None,
        description="List of category IDs to filter posters.",
        alias="categoryId",
    )
    sorting: SortingModel = Field(
        default=SortingModel(
            columnType=_ALLOWED_SORTING_COLUMN_TYPES[0],
            sortOrder=SortingOrder.DESCENDING,
        ),
        description="Sorting configuration for list.",
    )

    @property
    def dtnow(self) -> datetime:
        return self._dtnow

    @model_validator(mode="after")
    def validate_model(self):
        # If state_ids is provided → party_id must also be provided
        if self.state_id and self.party_id is None:
            raise ValueError("partyId must be provided when stateIds have value.")

        # Only one dependent category (party_id or category_id) can be provided
        if self.party_id and self.category_id:
            raise ValueError(
                "Only one of partyId or categoryId can be provided, not both"
            )

        # published_from <= published_to
        if self.published_from and self.published_to:
            if self.published_from > self.published_to:
                raise ValueError("publishedFrom must be <= publishedTo")

        # created_from <= created_to
        if self.created_from and self.created_to:
            if self.created_from > self.created_to:
                raise ValueError("createdFrom must be <= createdTo")

        if self.sorting.column_type not in _ALLOWED_SORTING_COLUMN_TYPES:
            raise ValueError(
                f"Invalid sorting column type '{self.sorting.column_type}'. "
                f"Allowed types are: {list(_ALLOWED_SORTING_COLUMN_TYPES)}"
            )

        self.sorting.sort_order = (
            SortingOrder.DESCENDING
            if not self.sorting.sort_order
            else self.sorting.sort_order
        )
        return self

    def get_mongo_sort_order(self) -> int:
        return (
            ASCENDING
            if self.sorting.sort_order == SortingOrder.ASCENDING
            else DESCENDING
        )

    def get_sort_specs(self, _type: _DependencyType) -> List[Tuple[str, int]]:

        column_name = _SORTING_COLUMN_MAPS.get(self.sorting.column_type, {}).get(_type)

        if not column_name:
            raise ValueError(
                f"Invalid sorting column type '{self.sorting.column_type}'"
                f"for dependency type '{_type}'. "
                f"Allowed types are: {list(_SORTING_COLUMN_MAPS.keys())}"
            )
        return [(column_name, self.get_mongo_sort_order())]


# endregion


# region Response


class UserModel(BaseResponse):
    """
    Represents the details of an owner entity with an ID and display name.
    Typically used in API responses that return ownership metadata.
    """

    id: str = Field(..., description="Unique identifier of the owner")
    name: Optional[str] = Field(default=None, description="Display name of the owner")


class StateModel(BaseResponse):
    id: str = Field(..., description="Unique identifier of the party")
    name: Optional[str] = Field(default=None, description="Full name of the party")
    code: Optional[str] = Field(default=None, description="Full name of the party")


class PartyModel(BaseResponse):
    """Represents a party or organization associated with the content."""

    id: str = Field(..., description="Unique identifier of the party")
    name: str = Field(..., description="Full name of the party")
    short_name: Optional[str] = Field(
        default=None, description="Abbreviated or short name of the party, if available"
    )
    logo_url: Optional[str] = Field(
        default=None, description="URL to the logo image of the party"
    )
    created_at: Optional[datetime] = Field(
        default=None, description="Date and time when the item was created"
    )
    created_by: Optional[UserModel] = Field(default=None, description="")
    is_published: bool = Field(default=False, description="")
    published_at: Optional[datetime] = Field(
        default=None,
        description="Date and time when the item was published, if applicable",
    )
    published_by: Optional[UserModel] = Field(default=None, description="")
    states: Optional[List[StateModel]] = Field(default=None, description="")


class CategoryModel(BaseResponse):
    """Represents a category to which the content belongs."""

    id: str = Field(..., description="Unique identifier of the category")
    name: str = Field(..., description="Name of the category")
    created_at: Optional[datetime] = Field(
        default=None, description="Date and time when the item was created"
    )
    created_by: Optional[UserModel] = Field(default=None, description="")
    is_published: bool = Field(default=False, description="")
    published_at: Optional[datetime] = Field(
        default=None,
        description="Date and time when the item was published, if applicable",
    )
    published_by: Optional[UserModel] = Field(default=None, description="")


class StatisticsModel(BaseResponse):
    """Statistics related to the content such as views, edits, and shares."""

    view_count: Optional[int] = Field(
        default=None, description="Number of times the content has been viewed"
    )
    edit_count: Optional[int] = Field(
        default=None, description="Number of times the content has been edited"
    )
    share_count: Optional[int] = Field(
        default=None, description="Number of times the content has been shared"
    )
    download_count: Optional[int] = Field(
        default=None, description="Number of times the content has been downloaded"
    )


class LanguageModel(BaseResponse):
    """Represents a language with its name, optional alternative name, and icon text."""

    id: str = Field(..., description="Unique identifier for the language")
    name: Optional[str] = Field(default=None, description="Language name")
    alt_name: Optional[str] = Field(
        default=None, description="Alternative name of the language"
    )
    icon_text: Optional[str] = Field(
        default=None, description="Short text or initial for icon display"
    )


class VideoStream(BaseResponse):
    """Represents a video stream with metadata including quality and dimensions."""

    url: str = Field(..., description="Direct URL to the video stream.")
    type: PosterVideoStreamType = Field(
        ..., description="Stream type (see PosterVideoStreamType)."
    )
    quality: PosterVideoStreamQuality = Field(
        ..., description="Stream quality level (see PosterVideoStreamQuality)."
    )
    quality_tag: Optional[str] = Field(
        default=None,
        description="Short tag identifier for the quality (e.g., 'SD', 'HD').",
    )
    quality_label: Optional[str] = Field(
        default=None, description="Human-readable quality label (e.g., '360p', '720p')."
    )
    width: Optional[int] = Field(
        default=None, description="Width of the video in pixels."
    )
    height: Optional[int] = Field(
        default=None, description="Height of the video in pixels."
    )

    def init_quality_meta(self) -> None:
        """Initialize quality label and tag metadata based on the quality enum."""
        quality_map = {
            PosterVideoStreamQuality.LOW: ("360p", "SD"),
            PosterVideoStreamQuality.MEDIUM: ("480p", "SD"),
            PosterVideoStreamQuality.HIGH: ("540p", "SD"),
            PosterVideoStreamQuality.HD720: ("720p", "HD"),
            PosterVideoStreamQuality.HD1080: ("1080p", "FHD"),
        }
        label, tag = quality_map.get(self.quality, (None, None))
        self.quality_label = label
        self.quality_tag = tag


class PaginatedPosterItem(BaseResponse, BasePaginatedItem):
    """Represents a single item in a paginated list of content."""

    id: str = Field(..., description="Unique identifier of the item")
    type: PosterType = Field(..., description="")
    title: str = Field(..., description="Title of the content item")
    created_at: datetime = Field(
        ..., description="Date and time when the item was created"
    )
    created_by: Optional[UserModel] = Field(default=None, description="")
    is_published: bool = Field(
        ..., description="Indicates whether the item is published"
    )
    published_at: Optional[datetime] = Field(
        default=None,
        description="Date and time when the item was published, if applicable",
    )
    published_by: Optional[UserModel] = Field(default=None, description="")
    poster_url: Optional[str] = Field(
        default=None, description="URL to the poster image of the content"
    )
    video_url: Optional[str] = Field(default=None, description="URL to the video file")
    video_streams: Optional[List[VideoStream]] = Field(
        default=None,
        description="List of URLs for downloading the video in different formats/resolutions",
    )
    total_size: Optional[int] = Field(
        default=None, description="Total size of the video file(s) in bytes"
    )
    is_active: bool = Field(..., description="Indicates whether the item is active")
    is_premium: bool = Field(..., description="")
    languages: Optional[List[LanguageModel]] = Field(default=None, description="")
    categories: Optional[List[CategoryModel]] = Field(
        default=None, description="List of categories associated with this item"
    )
    parties: Optional[List[PartyModel]] = Field(
        default=None,
        description="List of parties or organizations associated with this item",
    )
    statistics: StatisticsModel = Field(
        default_factory=StatisticsModel, description="Statistics related to this item"
    )


# endregion


# region Handler


class PaginatedPostersCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        cache_key_service: ICacheKeyService,
        poster_repo: Repository[Poster],
        poster_element_repo: Repository[PosterElement],
        poster_component_repo: Repository[PosterComponent],
        poster_category_map_repo: Repository[PosterCategoryMap],
        poster_attribute_repo: Repository[PosterExtendedAttribute],
        category_attr_repo: Repository[CategoryExtendedAttribute],
        party_repo: Repository[PoliticalParty],
        party_poster_repo: Repository[PoliticalPartyPoster],
        user_repo: Repository[User],
        lang_repo: Repository[Language],
        state_repo: Repository[CountryState],
    ) -> None:
        self._cache_store = cache_store
        self._cache_key_service = cache_key_service
        self._poster_repo = poster_repo
        self._poster_attribute_repo = poster_attribute_repo
        self._poster_element_repo = poster_element_repo
        self._poster_component_repo = poster_component_repo
        self._poster_category_map_repo = poster_category_map_repo
        self._category_attr_repo = category_attr_repo
        self._party_repo = party_repo
        self._party_poster_repo = party_poster_repo
        self._user_repo = user_repo
        self._lang_repo = lang_repo
        self._state_repo = state_repo

    @staticmethod
    def _collect_user_ids(
        obj: Any,
        user_ids: set[str],
        fields: tuple[str, ...] = ("created_by", "published_by"),
    ) -> None:
        for field in fields:
            if uid := getattr(getattr(obj, field, None), "id", None):
                user_ids.add(uid)

    @staticmethod
    def _resolve_user(
        user_ref: Optional[UserModel], user_maps: Dict[str, UserModel]
    ) -> Optional[UserModel]:
        if not user_ref:
            return None
        return user_maps.get(getattr(user_ref, "id"), None)

    async def _get_poster_parties(
        self, items: List[PaginatedPosterItem]
    ) -> Dict[str, List[PartyModel]]:
        poster_ids = {item.id for item in items}
        if not poster_ids:
            return {}

        pipeline = [
            {
                "$match": {
                    PoliticalPartyPoster.Fields.DELETED: False,
                    PoliticalPartyPoster.Fields.POSTER_ID: {"$in": list(poster_ids)},
                }
            },
            {
                "$lookup": {
                    "from": PoliticalParty.__collection__,
                    "localField": PoliticalPartyPoster.Fields.PARTY_ID,
                    "foreignField": PoliticalParty.Fields.ID,
                    "pipeline": [
                        {"$match": {PoliticalParty.Fields.DELETED: False}},
                        {
                            "$project": {
                                PoliticalParty.Fields.ID: 0,
                                PoliticalParty.Fields.NAME: 1,
                                PoliticalParty.Fields.SHORT_NAME: 1,
                                PoliticalParty.Fields.LOGO_URL: 1,
                            }
                        },
                    ],
                    "as": "party",
                }
            },
            {"$unwind": "$party"},
        ]

        cursor = self._party_poster_repo.get_async_collection().aggregate(pipeline)
        party_maps: Dict[str, List[PartyModel]] = {id: [] for id in poster_ids}
        state_ids: set[str] = set()
        async for entity in cursor:
            party_data = entity.get("party")
            poster_id = str(entity.get(PoliticalPartyPoster.Fields.POSTER_ID))
            if not party_data or not poster_id:
                continue

            if poster_id not in party_maps:
                continue

            # Create model with direct field access
            model = PartyModel(
                id=entity.get(PoliticalPartyPoster.Fields.PARTY_ID),
                name=party_data.get(PoliticalParty.Fields.NAME),
                short_name=party_data.get(PoliticalParty.Fields.SHORT_NAME),
                logo_url=party_data.get(PoliticalParty.Fields.LOGO_URL),
                created_at=entity.get(PoliticalPartyPoster.Fields.CREATED_AT),
                is_published=parse_bool(
                    entity.get(PoliticalPartyPoster.Fields.IS_PUBLISHED), False
                ),
                published_at=entity.get(PoliticalPartyPoster.Fields.PUBLISHED_AT),
            )

            sids = [
                str(x) for x in entity.get(PoliticalPartyPoster.Fields.STATE_IDS, [])
            ]
            state_ids.update(sids)
            model.states = [StateModel(id=x) for x in sids] or None

            if created_by := entity.get(PoliticalPartyPoster.Fields.CREATED_BY):
                model.created_by = UserModel(id=created_by)

            if published_by := entity.get(PoliticalPartyPoster.Fields.PUBLISHED_BY):
                model.published_by = UserModel(id=published_by)

            party_maps[poster_id].append(model)

        if state_ids:
            cursor = self._state_repo.get_async_collection().find(
                {
                    CountryState.Fields.DELETED: False,
                    CountryState.Fields.ID: {"$in": list(state_ids)},
                },
                {
                    CountryState.Fields.ID: 1,
                    CountryState.Fields.NAME: 1,
                    CountryState.Fields.ISO_CODE: 1,
                },
            )

            state_maps = {
                k: StateModel(id=k, name="Unknown", code="N/A") for k in state_ids
            }
            async for entity in cursor:
                sid = str(entity.get(CountryState.Fields.ID))
                if not sid or len(sid) != 24:
                    continue

                state_maps[sid] = StateModel(
                    id=sid,
                    name=entity.get(CountryState.Fields.NAME),
                    code=(str(CountryState.Fields.ISO_CODE)).lstrip("IN-"),
                )

            for _, parties in party_maps.items():
                for it in parties:
                    it.states = [
                        state_maps.get(st.id, st) for st in (it.states or [])
                    ] or None

        return party_maps

    async def _get_poster_categories(
        self, items: List[PaginatedPosterItem]
    ) -> Dict[str, List[CategoryModel]]:
        poster_ids = {item.id for item in items}
        if not poster_ids:
            return {}

        pipeline = [
            {
                "$match": {
                    PosterCategoryMap.Fields.DELETED: False,
                    PosterCategoryMap.Fields.POSTER_ID: {"$in": list(poster_ids)},
                    PosterCategoryMap.Fields.CATEGORY_ID: {
                        "$nin": ["676954b9ccb8e8e3d5f31123", "676954b9ccb8e8e3d5f31125"]
                    },
                }
            },
            {
                "$lookup": {
                    "from": Category.__collection__,
                    "localField": PosterCategoryMap.Fields.CATEGORY_ID,
                    "foreignField": Category.Fields.ID,
                    "pipeline": [
                        {"$match": {Category.Fields.DELETED: False}},
                        {"$project": {Category.Fields.ID: 1, Category.Fields.TITLE: 1}},
                    ],
                    "as": "cats",
                }
            },
            {"$unwind": "$cats"},
            {
                "$project": {
                    PosterCategoryMap.Fields.ID: 1,
                    PosterCategoryMap.Fields.POSTER_ID: 1,
                    PosterCategoryMap.Fields.CATEGORY_ID: 1,
                    PosterCategoryMap.Fields.CREATED_AT: 1,
                    PosterCategoryMap.Fields.CREATED_BY: 1,
                    PosterCategoryMap.Fields.IS_PUBLISHED: 1,
                    PosterCategoryMap.Fields.PUBLISHED_AT: 1,
                    PosterCategoryMap.Fields.PUBLISHED_BY: 1,
                    "CategoryTitle": f"$cats.{Category.Fields.TITLE}",
                }
            },
        ]
        cursor = self._poster_category_map_repo.get_async_collection().aggregate(
            pipeline
        )
        category_maps: Dict[str, List[CategoryModel]] = {id: [] for id in poster_ids}
        async for entity in cursor:
            poster_id = str(entity.get(PosterCategoryMap.Fields.POSTER_ID))
            if not poster_id:
                continue

            if poster_id not in category_maps:
                continue

            model = CategoryModel(
                id=entity.get(PosterCategoryMap.Fields.CATEGORY_ID),
                name=entity.get("CategoryTitle"),
                created_at=entity.get(PosterCategoryMap.Fields.CREATED_AT),
                is_published=parse_bool(
                    entity.get(PosterCategoryMap.Fields.IS_PUBLISHED), False
                ),
                published_at=entity.get(PosterCategoryMap.Fields.PUBLISHED_AT),
            )

            if created_by := entity.get(PosterCategoryMap.Fields.CREATED_BY):
                model.created_by = UserModel(id=created_by)

            if published_by := entity.get(PosterCategoryMap.Fields.PUBLISHED_BY):
                model.published_by = UserModel(id=published_by)
            category_maps[poster_id].append(model)

        return category_maps

    async def _get_poster_languages(
        self, items: List[PaginatedPosterItem]
    ) -> Dict[str, LanguageModel]:
        lang_ids = {lang.id for x in items for lang in (x.languages or [])}
        language_maps: Dict[str, Optional[LanguageModel]] = {
            id: None for id in lang_ids
        }
        if not lang_ids:
            return {}

        cursor = self._lang_repo.get_async_collection().find(
            {
                Language.Fields.DELETED: False,
                Language.Fields.ID: {"$in": list(lang_ids)},
            },
            {
                Language.Fields.ID: 1,
                Language.Fields.NAME: 1,
                Language.Fields.ALT_NAME: 1,
                Language.Fields.ICON_TEXT: 1,
            },
        )
        async for entity in cursor:
            lid = str(entity.get(Language.Fields.ID))
            if not lid or len(lid) != 24:
                continue

            language_maps[lid] = LanguageModel(
                id=lid,
                name=entity.get(Language.Fields.NAME),
                alt_name=entity.get(Language.Fields.ALT_NAME),
                icon_text=entity.get(Language.Fields.ICON_TEXT),
            )

        return {lid: lang for lid, lang in language_maps.items() if lang}

    async def _finalize_items(self, items: List[PaginatedPosterItem]) -> None:
        category_maps, party_maps, lang_maps = await asyncio_gather(
            self._get_poster_categories(items),
            self._get_poster_parties(items),
            self._get_poster_languages(items),
            return_exceptions=True,
        )

        if isinstance(category_maps, BaseException):
            raise category_maps

        if isinstance(party_maps, BaseException):
            raise party_maps

        if isinstance(lang_maps, BaseException):
            raise lang_maps

        user_ids: set[str] = set()
        for item in items:
            # categories
            if categories := category_maps.get(item.id):
                item.categories = categories
                for cat in categories:
                    self._collect_user_ids(cat, user_ids)

            # parties
            if parties := party_maps.get(item.id):
                item.parties = parties
                for party in parties:
                    self._collect_user_ids(party, user_ids)

            # item-level users
            self._collect_user_ids(item, user_ids)

        user_maps: Dict[str, UserModel] = {
            uid: UserModel(id=uid, name="Unknown") for uid in user_ids
        }
        cursor = self._user_repo.get_async_collection().find(
            {
                User.Fields.DELETED: False,
                User.Fields.ID: {"$in": list(user_ids)},
            },
            {User.Fields.ID: 1, User.Fields.DISPLAY_NAME: 1},
        )
        async for entity in cursor:
            uid = str(entity.get(User.Fields.ID))
            if not uid or len(uid) != 24:
                continue

            user_maps[uid] = UserModel(
                id=uid, name=entity.get(User.Fields.DISPLAY_NAME)
            )

        for it in items:
            it.created_by = self._resolve_user(it.created_by, user_maps)
            it.published_by = self._resolve_user(it.published_by, user_maps)
            it.languages = [
                lang_maps.get(lang.id, lang) for lang in (it.languages or [])
            ] or None

            # parties
            for party in it.parties or []:
                party.created_by = self._resolve_user(party.created_by, user_maps)
                party.published_by = self._resolve_user(party.published_by, user_maps)

            # categories
            for cat in it.categories or []:
                cat.created_by = self._resolve_user(cat.created_by, user_maps)
                cat.published_by = self._resolve_user(cat.published_by, user_maps)

    def _process_items(
        self,
        items: List[Any],
        cursor_keys: List[str],
        key: str = "poster",
        max_count: Optional[int] = None,
    ) -> List[PaginatedPosterItem]:
        paginated_items: List[PaginatedPosterItem] = []

        for it in items:
            if max_count and len(paginated_items) >= max_count:
                break

            if not isinstance(it, dict):
                _LOGGER.warning("Skipped non-dict item: %s", type(it))
                continue

            if not (pit := it.get(key)) or not isinstance(pit, dict):
                _LOGGER.debug("Skipped item with missing or invalid key: %s", key)
                continue

            model = PaginatedPosterItem(
                id=str(pit.get(Poster.Fields.ID)),
                type=parse_enum(
                    PosterType, pit.get(Poster.Fields.TYPE_ID, PosterType.PHOTO.value)
                ),
                title=str(pit.get(Poster.Fields.TITLE)),
                created_at=parse_datetime(pit.get(Poster.Fields.CREATED_AT)),
                created_by=UserModel(id=str(pit.get(Poster.Fields.CREATED_BY))),
                is_active=parse_bool(pit.get(Poster.Fields.IS_ACTIVE), False),
                is_published=parse_bool(pit.get(Poster.Fields.IS_PUBLISHED), False),
                is_premium=parse_bool(pit.get(Poster.Fields.IS_PREMIUM), True),
                poster_url=pit.get(Poster.Fields.POSTER_URL),
                video_url=pit.get(Poster.Fields.VIDEO_URL),
                statistics=StatisticsModel(
                    view_count=parse_int(pit.get(Poster.Fields.VIEW_COUNT), 0),
                    download_count=parse_int(pit.get(Poster.Fields.DOWNLOAD_COUNT), 0),
                    share_count=parse_int(pit.get(Poster.Fields.SHARE_COUNT), 0),
                ),
                languages=[
                    LanguageModel(id=x) for x in pit.get(Poster.Fields.LANGUAGE_IDS, [])
                ],
            )

            video_streams: List[VideoStream] = []
            for x in pit.get(Poster.Fields.VIDEO_STREAMS, []):
                vs = VideoStream(
                    url=x.get(PosterVideoStream.F.URL),
                    type=parse_enum(
                        PosterVideoStreamType,
                        x.get(
                            PosterVideoStream.F.TYPE_ID, PosterVideoStreamType.MP4.value
                        ),
                    ),
                    quality=parse_enum(
                        PosterVideoStreamQuality,
                        x.get(
                            PosterVideoStream.F.QUALITY_ID,
                            PosterVideoStreamQuality.HIGH.value,
                        ),
                    ),
                    width=parse_int(x.get(PosterVideoStream.F.WIDTH)),
                    height=parse_int(x.get(PosterVideoStream.F.HEIGHT)),
                )
                vs.init_quality_meta()
                video_streams.append(vs)

            if video_download_url := pit.get(Poster.Fields.VIDEO_DOWNLOAD_URL):
                vs = VideoStream(
                    url=video_download_url,
                    quality=PosterVideoStreamQuality.HIGH,
                    type=PosterVideoStreamType.MP4,
                    width=0,
                    height=0,
                )
                vs.init_quality_meta()
                video_streams.append(vs)

            model.video_streams = video_streams
            model.cursor = [it.get(k, None) for k in cursor_keys]

            _LOGGER.debug("Finished processing poster_id=%s", model.id)
            paginated_items.append(model)

        return paginated_items

    async def _get_category_posters(
        self,
        command: PaginatedPostersCommand,
        poster_filter: Dict[str, Any],
        poster_projection: Dict[str, Union[int, str]],
    ) -> PaginatedResponse[PaginatedPosterItem]:
        try:
            token = PaginationToken(
                page=command.page, direction=command.direction, token=command.token
            )

            if not command.token:
                cursor = self._category_attr_repo.get_async_collection().find(
                    {
                        CategoryExtendedAttribute.Fields.IS_ACTIVE: True,
                        CategoryExtendedAttribute.Fields.ENTITY_ID: command.category_id,
                        CategoryExtendedAttribute.Fields.KEY: CategoryExtendedAttribute.K.PC.PINNED_POSTER_ID,
                    },
                    {
                        CategoryExtendedAttribute.Fields.ID: 1,
                        CategoryExtendedAttribute.Fields.ENTITY_ID: 1,
                        CategoryExtendedAttribute.Fields.TEXT: 1,
                    },
                )

                if entities := await cursor.to_list(None):
                    token.pinned_ids = [
                        _id
                        for x in entities
                        if (_id := x.get(CategoryExtendedAttribute.Fields.TEXT))
                        and len(_id) == 24
                    ]
                    _LOGGER.debug("PinnedIds from category: %s", token.pinned_ids)

            facet = [
                {
                    "$lookup": {
                        "from": Poster.__collection__,
                        "localField": PosterCategoryMap.Fields.POSTER_ID,
                        "foreignField": Poster.Fields.ID,
                        "pipeline": [
                            {"$match": poster_filter},
                            {"$project": poster_projection},
                        ],
                        "as": "poster",
                    }
                },
                {"$unwind": "$poster"},
            ]

            sort_specs = command.get_sort_specs(_DependencyType.CATEGORY)
            tie_breakers = [
                (PosterCategoryMap.Fields.ID, command.get_mongo_sort_order())
            ]
            cursor_keys = [x[0] for x in (sort_specs + tie_breakers)]
            category_map_coll = self._poster_category_map_repo.get_async_collection()

            filters = {
                PosterCategoryMap.Fields.DELETED: False,
                PosterCategoryMap.Fields.CATEGORY_ID: command.category_id,
            }
            and_filter: List[Dict[str, Any]] = []

            if command.published_from and command.published_to:
                filters[PosterCategoryMap.Fields.PUBLISHED_AT] = {
                    "$gte": command.published_from,
                    "$lte": command.published_to,
                }

            if command.created_from and command.created_to:
                filters[PosterCategoryMap.Fields.CREATED_AT] = {
                    "$gte": command.created_from,
                    "$lte": command.created_to,
                }

            if command.language_ids:
                and_filter.append(
                    {
                        "$or": [
                            {PosterCategoryMap.Fields.LANGUAGE_IDS: {"$exists": False}},
                            {PosterCategoryMap.Fields.LANGUAGE_IDS: {"$size": 0}},
                            {
                                PosterCategoryMap.Fields.LANGUAGE_IDS: {
                                    "$in": command.language_ids
                                }
                            },
                        ]
                    }
                )

            if command.active is not None:
                filters[PosterCategoryMap.Fields.IS_ACTIVE] = command.active

            async def _load_items(
                max_results: int, load_pinned: bool = False
            ) -> List[PaginatedPosterItem]:
                list_items: List[PaginatedPosterItem] = []
                _filters = {**filters}

                if load_pinned and token.pinned_ids:
                    _filters[PosterCategoryMap.Fields.POSTER_ID] = {
                        "$in": token.pinned_ids
                    }
                    _LOGGER.debug("Loading pinned posters: %s", token.pinned_ids)
                elif token.pinned_ids:
                    _filters[PosterCategoryMap.Fields.POSTER_ID] = {
                        "$nin": token.pinned_ids
                    }
                    _LOGGER.debug("Excluding pinned posters: %s", token.pinned_ids)

                cursor_filter, cursor_sort = build_cursor_paging(
                    direction=command.direction,
                    sort_spec=sort_specs,
                    tie_breakers=tie_breakers,
                    cursor=token.get_cursor(cursor_keys, load_pinned),
                )
                while True:
                    _and_filter = [*and_filter]
                    if cursor_filter:
                        _LOGGER.debug("Applying pagination filter: %s", cursor_filter)
                        _and_filter.append(cursor_filter)
                    
                    match_stage: dict = dict(_filters)  # copy base filters
                    if _and_filter:
                        match_stage["$and"] = _and_filter
                   
                    pipeline = [
                        {"$match": match_stage},
                        {"$sort": dict(cursor_sort)},
                        {"$limit": max_results},
                        {
                            "$project": {
                                PosterCategoryMap.Fields.ID: 1,
                                PosterCategoryMap.Fields.POSTER_ID: 1,
                                PosterCategoryMap.Fields.CREATED_AT: 1,
                                PosterCategoryMap.Fields.PUBLISHED_AT: 1,
                            }
                        },
                        {
                            "$facet": {
                                "data": facet,
                                "lastSeen": [
                                    {
                                        "$group": {
                                            "_id": None,
                                            "last": {"$last": "$$ROOT"},
                                        }
                                    },
                                    {"$replaceWith": "$last"},
                                    {
                                        "$project": {
                                            PosterCategoryMap.Fields.ID: 1,
                                            PosterCategoryMap.Fields.CREATED_AT: 1,
                                            PosterCategoryMap.Fields.PUBLISHED_AT: 1,
                                        }
                                    },
                                ],
                            }
                        },
                    ]
                    
                    _LOGGER.debug(
                        "Running aggregation pipeline: %s",
                        json_dumps(pipeline, default=json_default),
                    )

                    command_cursor = category_map_coll.aggregate(pipeline)
                    result = next(iter(await command_cursor.to_list(None)), {})
                    last_seen = next(iter(result.get("lastSeen", [])), None)
                    if not result or not last_seen:
                        _LOGGER.info(
                            "No results returned from aggregation. Breaking pagination loop."
                        )
                        break

                    processed_items = self._process_items(
                        cursor_keys=cursor_keys,
                        items=result.get("data", []),
                        max_count=(max_results - len(list_items)),
                    )
                    _LOGGER.debug("Fetched %d posters", len(processed_items))
                    list_items.extend(processed_items)

                    if len(list_items) >= max_results:
                        list_items = list_items[: command.max_results]
                        _LOGGER.info("Reached max results limit.")
                        break

                    cursor_filter, cursor_sort = build_cursor_paging(
                        direction=command.direction,
                        sort_spec=sort_specs,
                        tie_breakers=tie_breakers,
                        cursor=(
                            {k: last_seen.get(k, None) for k in cursor_keys}
                            if isinstance(last_seen, dict)
                            else None
                        ),
                    )
                    _LOGGER.debug(
                        "Continuing pagination with filter: %s | sort: %s",
                        cursor_filter,
                        cursor_sort,
                    )

                return list_items

            merged_items: List[PaginatedPosterItem] = []
            if command.direction == "next":
                token.page += 1
                if token.pinned_ids and not token.pinned_done:
                    items = await _load_items(len(token.pinned_ids), True)

                    token.update_cursor(items, True)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < command.max_results:
                    token.pinned_done = True
                    remaining_count = command.max_results - fetched_count
                    items = await _load_items(remaining_count)
                    token.update_cursor(items)
                    merged_items.extend(items)

            elif command.direction == "prev":
                token.page -= 1
                if token.has_cursor():
                    items = await _load_items(command.max_results)
                    items.reverse()
                    token.update_cursor(items)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < command.max_results and token.pinned_ids:
                    remaining_count = command.max_results - fetched_count
                    items = await _load_items(remaining_count, True)
                    items.reverse()
                    token.update_cursor(items, True)
                    merged_items[:0] = items

            await self._finalize_items(merged_items)
            return PaginatedResponse.success(
                items=merged_items,
                info_type=PaginatedTokenPageInfo,
                next_page_token=(
                    command.generate_token(
                        payload=token.get_payload("next"), direction="next"
                    )
                    if len(merged_items) >= command.max_results
                    else None
                ),
                previous_page_token=(
                    command.generate_token(
                        payload=token.get_payload("prev"), direction="prev"
                    )
                    if command.token and token.page != 1
                    else None
                ),
            )

        except Exception as exc:
            raise exc

    async def _get_party_posters(
        self,
        command: PaginatedPostersCommand,
        poster_filter: Dict[str, Any],
        poster_projection: Dict[str, Union[int, str]],
    ) -> PaginatedResponse[PaginatedPosterItem]:

        try:
            token = PaginationToken(
                page=command.page, direction=command.direction, token=command.token
            )

            if not command.token and (
                party := await self._party_repo.get_async_collection().find_one(
                    {
                        PoliticalParty.Fields.IS_ACTIVE: True,
                        PoliticalParty.Fields.DELETED: False,
                        PoliticalParty.Fields.ID: command.party_id,
                    },
                    {
                        PoliticalParty.Fields.ID: 1,
                        PoliticalParty.Fields.PINNED_POSTER_IDS: 1,
                        PoliticalParty.Fields.PINNED_POSTER_STATE_MAPS: 1,
                    },
                )
            ):
                _state_maps = party.get(
                    PoliticalParty.Fields.PINNED_POSTER_STATE_MAPS, {}
                )
                token.pinned_ids = [
                    pid
                    for pid in party.get(PoliticalParty.Fields.PINNED_POSTER_IDS, [])
                    if pid not in _state_maps
                    or command.state_id in _state_maps.get(pid, [])
                ]

                _LOGGER.debug("Resolved pinned_ids from party: %s", token.pinned_ids)

            facet = [
                {
                    "$lookup": {
                        "from": Poster.__collection__,
                        "localField": PoliticalPartyPoster.Fields.POSTER_ID,
                        "foreignField": Poster.Fields.ID,
                        "pipeline": [
                            {"$match": poster_filter},
                            {"$project": poster_projection},
                        ],
                        "as": "poster",
                    }
                },
                {"$unwind": "$poster"},
            ]

            sort_specs = command.get_sort_specs(_DependencyType.PARTY)
            tie_breakers = [
                (PoliticalPartyPoster.Fields.ID, command.get_mongo_sort_order())
            ]
            cursor_keys = [x[0] for x in (sort_specs + tie_breakers)]
            party_poster_coll = self._party_poster_repo.get_async_collection()

            filters = {
                PoliticalPartyPoster.Fields.DELETED: False,
                PoliticalPartyPoster.Fields.PARTY_ID: command.party_id,
            }

            and_filter: List[Dict[str, Any]] = []
            
            if command.state_id:
                and_filter.append({
                    "$or": [
                        {PoliticalPartyPoster.Fields.STATE_IDS: {"$exists": False}},
                        {PoliticalPartyPoster.Fields.STATE_IDS: {"$size": 0}},
                        {PoliticalPartyPoster.Fields.STATE_IDS: command.state_id},
                    ],
                })

            if command.published_from and command.published_to:
                filters[PoliticalPartyPoster.Fields.PUBLISHED_AT] = {
                    "$gte": command.published_from,
                    "$lte": command.published_to,
                }

            if command.created_from and command.created_to:
                filters[PoliticalPartyPoster.Fields.CREATED_AT] = {
                    "$gte": command.created_from,
                    "$lte": command.created_to,
                }

            if command.language_ids:
                and_filter.append(
                    {
                        "$or": [
                            {PoliticalPartyPoster.Fields.LANGUAGE_IDS: {"$exists": False}},
                            {PoliticalPartyPoster.Fields.LANGUAGE_IDS: {"$size": 0}},
                            {
                                PoliticalPartyPoster.Fields.LANGUAGE_IDS: {
                                    "$in": command.language_ids
                                }
                            },
                        ]
                    }
                )

            if command.active is not None:
                filters[PoliticalPartyPoster.Fields.IS_ACTIVE] = command.active

            async def _load_items(
                max_results: int, load_pinned: bool = False
            ) -> List[PaginatedPosterItem]:
                list_items: List[PaginatedPosterItem] = []
                _filters = {**filters}
                if load_pinned and token.pinned_ids:
                    _filters[PoliticalPartyPoster.Fields.POSTER_ID] = {
                        "$in": token.pinned_ids
                    }
                    _LOGGER.debug("Loading pinned posters: %s", token.pinned_ids)
                elif token.pinned_ids:
                    _filters[PoliticalPartyPoster.Fields.POSTER_ID] = {
                        "$nin": token.pinned_ids
                    }
                    _LOGGER.debug("Excluding pinned posters: %s", token.pinned_ids)

                cursor_filter, cursor_sort = build_cursor_paging(
                    direction=command.direction,
                    sort_spec=sort_specs,
                    tie_breakers=tie_breakers,
                    cursor=token.get_cursor(cursor_keys, load_pinned),
                )
                while True:
                    _and_filter = [*and_filter]
                    if cursor_filter:
                        _LOGGER.debug("Applying pagination filter: %s", cursor_filter)
                        _and_filter.append(cursor_filter)
                        
                    match_stage: dict = dict(_filters)  # copy base filters
                    if _and_filter:
                        match_stage["$and"] = _and_filter

                    pipeline = [
                        {"$match": match_stage},
                        {"$sort": dict(cursor_sort)},
                        {"$limit": max_results},
                        {
                            "$project": {
                                PoliticalPartyPoster.Fields.ID: 1,
                                PoliticalPartyPoster.Fields.POSTER_ID: 1,
                                PoliticalPartyPoster.Fields.CREATED_AT: 1,
                                PoliticalPartyPoster.Fields.PUBLISHED_AT: 1,
                            }
                        },
                        {
                            "$facet": {
                                "data": facet,
                                "lastSeen": [
                                    {
                                        "$group": {
                                            "_id": None,
                                            "last": {"$last": "$$ROOT"},
                                        }
                                    },
                                    {"$replaceWith": "$last"},
                                    {
                                        "$project": {
                                            PoliticalPartyPoster.Fields.ID: 1,
                                            PoliticalPartyPoster.Fields.CREATED_AT: 1,
                                            PoliticalPartyPoster.Fields.PUBLISHED_AT: 1,
                                        }
                                    },
                                ],
                            }
                        },
                    ]

                    _LOGGER.debug(
                        "Running aggregation pipeline: %s",
                        json_dumps(pipeline, default=json_default),
                    )

                    command_cursor = party_poster_coll.aggregate(pipeline)
                    result = next(iter(await command_cursor.to_list(None)), {})
                    last_seen = next(iter(result.get("lastSeen", [])), None)
                    if not result or not last_seen:
                        _LOGGER.info(
                            "No results returned from aggregation. Breaking pagination loop."
                        )
                        break

                    processed_items = self._process_items(
                        cursor_keys=cursor_keys,
                        items=result.get("data", []),
                        max_count=(max_results - len(list_items)),
                    )
                    _LOGGER.debug("Fetched %d posters", len(processed_items))
                    list_items.extend(processed_items)

                    if len(list_items) >= max_results:
                        list_items = list_items[: command.max_results]
                        _LOGGER.info("Reached max results limit.")
                        break

                    cursor_filter, cursor_sort = build_cursor_paging(
                        direction=command.direction,
                        sort_spec=sort_specs,
                        tie_breakers=tie_breakers,
                        cursor=(
                            {k: last_seen.get(k, None) for k in cursor_keys}
                            if isinstance(last_seen, dict)
                            else None
                        ),
                    )
                    _LOGGER.debug(
                        "Continuing pagination with filter: %s | sort: %s",
                        cursor_filter,
                        cursor_sort,
                    )

                return list_items

            merged_items: List[PaginatedPosterItem] = []
            if command.direction == "next":
                token.page += 1
                if token.pinned_ids and not token.pinned_done:
                    items = await _load_items(len(token.pinned_ids), True)

                    token.update_cursor(items, True)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < command.max_results:
                    token.pinned_done = True
                    remaining_count = command.max_results - fetched_count
                    items = await _load_items(remaining_count)
                    token.update_cursor(items)
                    merged_items.extend(items)

            elif command.direction == "prev":
                token.page -= 1
                if token.has_cursor():
                    items = await _load_items(command.max_results)
                    items.reverse()
                    token.update_cursor(items)
                    merged_items.extend(items)

                fetched_count = len(merged_items)
                if fetched_count < command.max_results and token.pinned_ids:
                    remaining_count = command.max_results - fetched_count
                    items = await _load_items(remaining_count, True)
                    items.reverse()
                    token.update_cursor(items, True)
                    merged_items[:0] = items

            await self._finalize_items(merged_items)
            return PaginatedResponse.success(
                items=merged_items,
                info_type=PaginatedTokenPageInfo,
                next_page_token=(
                    command.generate_token(
                        payload=token.get_payload("next"), direction="next"
                    )
                    if len(merged_items) >= command.max_results
                    else None
                ),
                previous_page_token=(
                    command.generate_token(
                        payload=token.get_payload("prev"), direction="prev"
                    )
                    if command.token and token.page != 1
                    else None
                ),
            )

        except ValidationError as exc:
            raise exc

        except Exception as exc:
            raise exc

    async def _get_posters(
        self,
        command: PaginatedPostersCommand,
        poster_filter: Dict[str, Any],
        poster_projection: Dict[str, Union[int, str]],
    ) -> PaginatedResponse[PaginatedPosterItem]:
        try:
            token = PaginationToken(
                page=command.page, direction=command.direction, token=command.token
            )

            if command.political:
                poster_filter[Poster.Fields.MARK_POLITICAL] = True

            sort_specs = command.get_sort_specs(_DependencyType.NONE)
            tie_breakers = [(Poster.Fields.ID, command.get_mongo_sort_order())]
            cursor_keys = [x[0] for x in (sort_specs + tie_breakers)]

            cursor_filter, cursor_sort = build_cursor_paging(
                direction=command.direction,
                sort_spec=sort_specs,
                tie_breakers=tie_breakers,
                cursor=token.get_cursor(cursor_keys, False),
            )

            if cursor_filter:
                _LOGGER.debug("Applying pagination filter: %s", cursor_filter)
                poster_filter.update(cursor_filter)

            pipeline = [
                {"$match": poster_filter},
                {"$sort": dict(cursor_sort)},
                {"$limit": command.max_results},
                {"$project": poster_projection},
            ]

            _LOGGER.debug(
                "Running aggregation pipeline: %s",
                json_dumps(pipeline, default=json_default),
            )

            async def _load_items() -> List[PaginatedPosterItem]:
                cursor = self._poster_repo.get_async_collection().aggregate(pipeline)
                entities = []
                async for entity in cursor:
                    item = {k: entity.get(k) for k in cursor_keys}
                    item["poster"] = entity
                    entities.append(item)

                processed_items = self._process_items(
                    cursor_keys=cursor_keys,
                    items=entities,
                    max_count=command.max_results,
                )
                _LOGGER.debug("Fetched %d posters", len(processed_items))

                return processed_items

            list_items: List[PaginatedPosterItem] = []
            if command.direction == "next":
                token.page += 1
                list_items = await _load_items()
                token.update_cursor(list_items)

            elif command.direction == "prev":
                token.page -= 1
                list_items = await _load_items()
                list_items.reverse()
                token.update_cursor(list_items)

            await self._finalize_items(list_items)
            return PaginatedResponse.success(
                items=list_items,
                info_type=PaginatedTokenPageInfo,
                next_page_token=(
                    command.generate_token(
                        payload=token.get_payload("next"), direction="next"
                    )
                    if len(list_items) >= command.max_results
                    else None
                ),
                previous_page_token=(
                    command.generate_token(
                        payload=token.get_payload("prev"), direction="prev"
                    )
                    if command.token and token.page != 1
                    else None
                ),
            )

        except ValidationError as exc:
            raise exc

        except Exception as exc:
            raise exc

    async def handle(
        self, command: PaginatedPostersCommand
    ) -> PaginatedResponse[PaginatedPosterItem]:

        filters: Dict[str, Any] = {Poster.Fields.DELETED: False}
        if command.published_from and command.published_to:
            filters[Poster.Fields.PUBLISHED_AT] = {
                "$gte": command.published_from,
                "$lte": command.published_to,
            }

        if command.created_from and command.created_to:
            filters[Poster.Fields.CREATED_AT] = {
                "$gte": command.created_from,
                "$lte": command.created_to,
            }

        if command.language_ids:
            filters["$or"] = [
                {Poster.Fields.LANGUAGE_IDS: {"$exists": False}},
                {Poster.Fields.LANGUAGE_IDS: {"$size": 0}},
                {Poster.Fields.LANGUAGE_IDS: {"$in": command.language_ids}},
            ]

        if command.active is not None:
            filters[Poster.Fields.IS_ACTIVE] = command.active

        if command.poster_type:
            filters[Poster.Fields.TYPE_ID] = command.poster_type.value

        projections: Dict[str, Any] = {
            Poster.Fields.ID: 1,
            Poster.Fields.TYPE_ID: 1,
            Poster.Fields.TITLE: 1,
            Poster.Fields.CREATED_AT: 1,
            Poster.Fields.CREATED_BY: 1,
            Poster.Fields.IS_PUBLISHED: 1,
            Poster.Fields.PUBLISHED_AT: 1,
            Poster.Fields.PUBLISHED_BY: 1,
            Poster.Fields.POSTER_URL: 1,
            Poster.Fields.VIDEO_URL: 1,
            Poster.Fields.VIDEO_DOWNLOAD_URL: 1,
            Poster.Fields.VIDEO_STREAMS: 1,
            Poster.Fields.TOTAL_SIZE: 1,
            Poster.Fields.VIEW_COUNT: 1,
            Poster.Fields.DOWNLOAD_COUNT: 1,
            Poster.Fields.SHARE_COUNT: 1,
            Poster.Fields.IS_PREMIUM: 1,
            Poster.Fields.LANGUAGE_IDS: 1,
            Poster.Fields.IS_ACTIVE: 1,
        }

        if command.party_id:
            _LOGGER.debug(
                "Command has party_id=%s. Fetching party posters.", command.party_id
            )
            return await self._get_party_posters(
                command=command, poster_filter=filters, poster_projection=projections
            )
        elif command.category_id:
            _LOGGER.debug(
                f"Command has category_id:[{','.join(command.category_id)}]."
                " Fetching category posters."
            )
            return await self._get_category_posters(
                command=command, poster_filter=filters, poster_projection=projections
            )

        _LOGGER.debug("Normal Command. Fetching posters.")
        return await self._get_posters(
            command=command, poster_filter=filters, poster_projection=projections
        )


# endregion
