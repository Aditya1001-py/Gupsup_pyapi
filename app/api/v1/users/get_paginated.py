from pymongo import DESCENDING, ASCENDING
from logging import getLogger
from pydantic import Field, PrivateAttr, model_validator
from typing import Any, Dict, List, Optional, Tuple, cast
from asyncio import gather as asyncio_gather
from fastapi import HTTPException
from starlette.status import (
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_422_UNPROCESSABLE_CONTENT,
)

from ....schemas.enums import Availability
from ....schemas.base import SortingModel, SortingOrder, CacheableModel
from ....schemas.commands import PaginatedTokenCommand
from ....schemas.responses import (
    BaseResponse,
    PaginatedTokenResponse,
    PaginatedTokenPageInfo,
)
from ....core.base import (
    UniqueId,
    BasePaginatedItem,
    BaseCommandHandler,
    PaginationToken,
)
from ....core.cache import ICacheStore
from ....core.utils import (
    build_cursor_paging,
    parse_enum,
)
from ....data.repository import Repository
from ....data.models.user import User, UserPresence, Gender, UserExtendedAttribute
from ....data.models.language import Language
from ....data.models.taxonomy import TaxonomyTerm, Taxonomy, TaxonomyRelation


_LOGGER = getLogger(__name__)
_ALLOWED_SORTING_COLUMN_TYPES = ["rating"]


class PaginatedUsersCommand(PaginatedTokenCommand, CacheableModel):
    """
    Paginated query model for retrieving online users (non-experts) with filtering and cursor-based sorting.

    Rules:
    - Default sorting is presence-based (LastSeenAt DESC).
    - Rating-based sorting is applied ONLY when explicitly requested.
    - Only online users who are NOT experts are included.
    - No offline users are fetched.
    """

    __cache_key__ = f"{User.__name__}:{__qualname__}:"

    language_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of language IDs to filter users.",
    )

    tag_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of tag IDs to filter users.",
    )

    sorting: Optional[SortingModel] = Field(
        default=None,
        description="Optional sorting configuration.",
    )

    def get_mongo_sort_order(self) -> int:
        return (
            ASCENDING
            if self.sorting and self.sorting.sort_order == SortingOrder.ASCENDING
            else DESCENDING
        )

    def get_sort_specs(self) -> List[Tuple[str, int]]:
        """
        Returns MongoDB sort specification.

        Guarantees:
        - Cursor-safe
        - Deterministic
        - Rating applied only when user explicitly selects it
        - Sorted by last seen and ID
        """
        sort_specs: List[Tuple[str, int]] = []
        if self.sorting and self.sorting.column_type == "rating":
            order = self.get_mongo_sort_order()
            sort_specs.extend(
                [
                    (UserPresence.F.USER_AVERAGE_RATING, order),
                    (UserPresence.F.USER_RATING_COUNT, order),
                ]
            )

        sort_specs.extend(
            [
                # Primary: not busy first (false < true)
                (UserPresence.F.IS_BUSY, ASCENDING),
                # Secondary: recent users first
                (UserPresence.F.LAST_SEEN_AT, DESCENDING),
                # Stable cursor pagination
                (UserPresence.F.ID, DESCENDING),
            ]
        )
        return sort_specs

    @model_validator(mode="after")
    def validate_model(self):
        if not self.sorting:
            return self

        if self.sorting.column_type not in _ALLOWED_SORTING_COLUMN_TYPES:
            raise ValueError(
                f"Invalid sorting column type '{self.sorting.column_type}'. "
                f"Allowed types are: {list(_ALLOWED_SORTING_COLUMN_TYPES)}"
            )

        if not self.sorting.sort_order:
            self.sorting.sort_order = SortingOrder.DESCENDING

        return self

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)
        self.cache_ttl = 60  # 1 minute


class LanguageModel(BaseResponse):
    """Language item for user."""

    id: UniqueId = Field(..., description="Unique identifier for the language.")
    code: str = Field(..., description="Language code (e.g., 'en', 'hi').")
    title: str = Field(..., description="Display title of the language.")
    alt_title: Optional[str] = Field(
        default=None, description="Localized alternative title."
    )
    icon_text: Optional[str] = Field(
        default=None, description="Text or emoji representation of the language icon."
    )


class TagModel(BaseResponse):
    """Tag item for user."""

    id: UniqueId = Field(..., description="Unique identifier of the tag.")
    name: str = Field(..., description="Name of the tag.")


class ProfileDpModel(BaseResponse):
    """Profile display picture model."""

    id: UniqueId = Field(..., description="Identifier of the profile picture.")
    url: str = Field(..., description="URL of the profile picture.")


class PaginatedUserItem(BaseResponse, BasePaginatedItem):
    """User item in the paginated response."""

    __language_id: Optional[UniqueId] = PrivateAttr(default=None)
    __tag_ids: Optional[List[UniqueId]] = PrivateAttr(default=None)

    id: UniqueId = Field(..., description="User's unique id")
    name: str = Field(..., description="User's full name")
    gender: Optional[Gender] = Field(default=None, description="User's gender")
    profile_dp: Optional[ProfileDpModel] = Field(
        default=None, description="User's profile display picture"
    )
    language: Optional[LanguageModel] = Field(
        default=None, description="Language spoken by the user"
    )
    tags: Optional[List[TagModel]] = Field(default=None, description="User's tags")
    status: Availability = Field(
        default=Availability.OFFLINE, description="User's availability status"
    )
    rating: Optional[float] = Field(default=None, description="User's rating (0-5)")

    @property
    def language_id(self) -> Optional[UniqueId]:
        return self.__language_id

    @language_id.setter
    def language_id(self, lang_id: Optional[UniqueId]) -> None:
        self.__language_id = lang_id

    @property
    def tag_ids(self) -> Optional[List[UniqueId]]:
        return self.__tag_ids

    @tag_ids.setter
    def tag_ids(self, ids: Optional[List[UniqueId]]) -> None:
        self.__tag_ids = ids


class PaginatedUsersCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        lang_repo: Repository[Language],
        presence_repo: Repository[UserPresence],
        taxonomy_term_repo: Repository[TaxonomyTerm],
        user_attr_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self.__cache_store = cache_store
        self.__lang_repo = lang_repo
        self.__presence_repo = presence_repo
        self.__taxonomy_term_repo = taxonomy_term_repo
        self.__user_attr_repo = user_attr_repo

    async def __get_tags(
        self,
        items: List[PaginatedUserItem],
    ) -> Dict[UniqueId, List[TagModel]]:
        """Fetches and maps tags for the given users."""

        tag_ids = {tid for item in items for tid in (item.tag_ids or [])}
        if not tag_ids:
            return {}

        cursor = self.__taxonomy_term_repo.get_async_collection().find(
            {
                TaxonomyTerm.F.DELETED: False,
                TaxonomyTerm.F.IS_ACTIVE: True,
                TaxonomyTerm.F.ID: {"$in": list(tag_ids)},
                TaxonomyTerm.F.TAXONOMY_ID: UniqueId(Taxonomy.I.USER_TAG),
            },
            {
                TaxonomyTerm.F.ID: 1,
                TaxonomyTerm.F.NAME: 1,
            },
        )
        term_map: Dict[UniqueId, TagModel] = {}
        async for doc in cursor:
            term_id = UniqueId(doc[TaxonomyTerm.F.ID])
            term_map[term_id] = TagModel(
                id=term_id,
                name=doc.get(TaxonomyTerm.F.NAME),
            )

        result: Dict[UniqueId, List[TagModel]] = {}
        for item in items:
            if item.tag_ids:
                result[item.id] = [
                    term_map[tid] for tid in item.tag_ids if tid in term_map
                ]

        return result

    async def __get_language(
        self, items: List[PaginatedUserItem]
    ) -> Dict[UniqueId, LanguageModel]:
        """Fetches and maps language for the given users."""

        lang_ids = {item.language_id for item in items if item.language_id}
        if not lang_ids:
            return {}

        cursor = self.__lang_repo.get_async_collection().find(
            {
                Language.F.DELETED: False,
                Language.F.IS_ACTIVE: True,
                Language.F.ID: {"$in": list(lang_ids)},
            },
            {
                Language.F.ID: 1,
                Language.F.NAME: 1,
                Language.F.CODE: 1,
                Language.F.ALT_NAME: 1,
                Language.F.ICON_TEXT: 1,
            },
        )

        language_map: Dict[UniqueId, LanguageModel] = {}
        async for entity in cursor:
            if not isinstance(entity, dict):
                continue

            lid = UniqueId(entity.get(Language.F.ID))
            language_map[lid] = LanguageModel(
                id=str(lid),
                title=entity.get(Language.F.NAME),
                code=entity.get(Language.F.CODE),
                alt_title=entity.get(Language.F.ALT_NAME),
                icon_text=entity.get(Language.F.ICON_TEXT),
            )

        return language_map

    async def __get_profile_dps(
        self, items: List[PaginatedUserItem]
    ) -> Dict[UniqueId, ProfileDpModel]:
        """Fetches and maps profile display pictures for the given users."""

        user_ids = {item.id for item in items}
        if not user_ids:
            return {}

        entities = await self.__user_attr_repo.find_async(
            {
                UserExtendedAttribute.F.IS_ACTIVE: True,
                UserExtendedAttribute.F.ENTITY_ID: {"$in": list(user_ids)},
                UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
            },
            include_deleted=False,
        )

        profile_dp_map: Dict[UniqueId, ProfileDpModel] = {}
        for entity in entities:
            profile_dp_map[entity.entity_id] = ProfileDpModel(
                id=UniqueId(entity.external_id),
                url=entity.text,
            )

        return profile_dp_map

    async def __finalize_items(self, items: List[PaginatedUserItem]) -> None:
        tag_map, language_map, dp_map = await asyncio_gather(
            self.__get_tags(items),
            self.__get_language(items),
            self.__get_profile_dps(items),
            return_exceptions=True,
        )

        if isinstance(tag_map, BaseException):
            raise tag_map

        if isinstance(language_map, BaseException):
            raise language_map

        if isinstance(dp_map, BaseException):
            raise dp_map

        for it in items:
            it.language = language_map.get(it.language_id) if it.language_id else None
            it.tags = tag_map.get(it.id, []) or None
            it.profile_dp = dp_map.get(it.id)

    def __process_items(
        self,
        items: List[Any],
        max_count: Optional[int] = None,
        cursor_keys: Optional[List[str]] = None,
    ) -> List[PaginatedUserItem]:
        paginated_items: List[PaginatedUserItem] = []

        for it in items:
            if max_count and len(paginated_items) >= max_count:
                break

            if not isinstance(it, dict):
                _LOGGER.warning("Skipped non-dict item: %s", type(it))
                continue

            if not (uit := it.get("user")) or not isinstance(uit, dict):
                _LOGGER.debug(
                    "Skipped item with missing or invalid 'user' field: %s", it
                )
                continue

            model = PaginatedUserItem(
                id=uit.get(User.F.ID),
                name=str(uit.get(User.F.DISPLAY_NAME)),
                gender=parse_enum(Gender, uit.get(User.F.GENDER_ID), None),
                status=(
                    Availability.BUSY
                    if it.get(UserPresence.F.IS_BUSY, False)
                    else Availability.ONLINE
                ),
            )

            model.tag_ids = it.get(UserPresence.F.USER_TAG_IDS)
            model.language_id = it.get(UserPresence.F.USER_LANGUAGE_ID)

            rating = it.get(UserPresence.F.USER_AVERAGE_RATING)
            if rating and rating > 0:
                model.rating = round(rating, 1)

            model.cursor = [it.get(k, None) for k in (cursor_keys or [])]

            _LOGGER.debug(
                "Finished processing user_id=%s, cursor=%s", model.id, model.cursor
            )
            paginated_items.append(model)

        return paginated_items

    def __shuffle_items(self, items: List[PaginatedUserItem]) -> None:
        """Randomly shuffles the list of paginated user items in place."""
        from random import shuffle

        online_items = [x for x in items if x.status == Availability.ONLINE]
        shuffle(online_items)
        other_items = [x for x in items if x.status != Availability.ONLINE]
        shuffle(other_items)
        items.clear()
        items.extend(online_items + other_items)

    async def handle(
        self, command: PaginatedUsersCommand
    ) -> PaginatedTokenResponse[PaginatedUserItem]:
        _LOGGER.info("Handling PaginatedUsersCommand: %s", command)
        try:

            cache_key = command.prepare_cache_key(self.__cache_store)
            # if not command.bypass_cache:
            #     response = await self.__cache_store.get_async(cache_key)
            #     if response := cast(PaginatedTokenResponse, response):
            #         _LOGGER.debug("Cache hit for Key: %s", cache_key)
            #         response.shuffle()
            #         return response

            _LOGGER.debug("Cache miss for PaginatedUsersCommand: %s", cache_key)

            if command.direction != "next":
                raise HTTPException(
                    status_code=HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=["Only 'next' pagination direction is supported."],
                )

            token = PaginationToken(
                page=command.page, direction=command.direction, token=command.token
            )
            _LOGGER.debug("Initialized pagination token: %s", token)

            sort_specs = command.get_sort_specs()
            cursor_keys = [x[0] for x in sort_specs]

            filters = {UserPresence.F.IS_EXPERT: False}
            and_filters: List[Dict[str, Any]] = []

            # Apply language filter if provided
            if command.language_ids:
                and_filters.append(
                    {
                        "$or": [
                            {UserPresence.F.USER_LANGUAGE_ID: {"$exists": False}},
                            {
                                UserPresence.F.USER_LANGUAGE_ID: {
                                    "$in": command.language_ids
                                }
                            },
                        ]
                    }
                )
                _LOGGER.info(
                    "Applying language filter for language_ids: %s",
                    command.language_ids,
                )

            # Apply tag filter if provided
            if command.tag_ids:
                and_filters.append(
                    {
                        "$or": [
                            {UserPresence.F.USER_TAG_IDS: {"$exists": False}},
                            {UserPresence.F.USER_TAG_IDS: {"$in": command.tag_ids}},
                        ]
                    }
                )
                _LOGGER.info(
                    "Applying tag filter for tag_ids: %s",
                    command.tag_ids,
                )

            # Pipeline stages for joining User
            facet = [
                {
                    "$lookup": {
                        "from": User.__collection__,
                        "localField": UserPresence.F.USER_ID,
                        "foreignField": User.F.ID,
                        "pipeline": [
                            {"$match": {User.F.DELETED: False, User.F.IS_ACTIVE: True}},
                            {
                                "$project": {
                                    User.F.ID: 1,
                                    User.F.DISPLAY_NAME: 1,
                                    User.F.GENDER_ID: 1,
                                }
                            },
                        ],
                        "as": "user",
                    }
                },
                {"$unwind": "$user"},
            ]

            token.move_next()
            collection = self.__presence_repo.get_async_collection()
            merged_items: List[PaginatedUserItem] = []
            cursor_filter, cursor_sort = build_cursor_paging(
                direction=command.direction,
                sort_keys=sort_specs,
                cursor=token.get_cursor(cursor_keys, False),
            )

            while True:
                _and_filters = [*and_filters]
                if cursor_filter:
                    _LOGGER.debug("Applying pagination filter: %s", cursor_filter)
                    _and_filters.append(cursor_filter)

                match_stage = {**filters}
                if _and_filters:
                    match_stage["$and"] = _and_filters

                pipeline = [
                    {"$match": match_stage},
                    {"$sort": dict(cursor_sort)},
                    {"$limit": command.max_results},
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
                            ],
                        }
                    },
                ]
                _LOGGER.debug("Executing aggregation pipeline: %s", pipeline)

                command_cursor = collection.aggregate(pipeline)
                result = next(iter(await command_cursor.to_list(None)), {})
                last_seen = next(iter(result.get("lastSeen", [])), None)

                if not result or not last_seen:
                    _LOGGER.info(
                        "No results returned from aggregation. Breaking pagination loop."
                    )
                    break

                processed_items = self.__process_items(
                    cursor_keys=cursor_keys,
                    items=result.get("data", []),
                    max_count=(command.max_results - len(merged_items)),
                )
                _LOGGER.debug("Fetched %d users", len(processed_items))
                merged_items.extend(processed_items)

                if len(merged_items) >= command.max_results:
                    merged_items = merged_items[: command.max_results]
                    _LOGGER.debug("Reached max results limit.")
                    break

                cursor_filter, cursor_sort = build_cursor_paging(
                    direction=command.direction,
                    sort_keys=sort_specs,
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

            token.update_cursor(merged_items)
            await self.__finalize_items(merged_items)

            next_payload = token.get_payload("next")
            _LOGGER.debug("Next payload: %s", next_payload)
            next_token = (
                command.generate_token(payload=next_payload, direction="next")
                if len(merged_items) >= command.max_results and next_payload
                else None
            )

            response = PaginatedTokenResponse.success(
                items=merged_items,
                page_info=PaginatedTokenPageInfo(next_page_token=next_token),
            )
            self.__shuffle_items(response.items)
            # await self.__cache_store.set_async(cache_key, response)
            return response

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception("Error handling PaginatedUsersCommand")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=["An error occurred while retrieving users.", str(exc)],
            )
