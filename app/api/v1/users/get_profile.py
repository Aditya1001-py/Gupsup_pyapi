from datetime import datetime
from logging import getLogger
from typing import Optional, List
from fastapi import HTTPException
from pydantic import Field, PrivateAttr
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR, HTTP_404_NOT_FOUND

from ....core.base import UniqueId, BaseQueryHandler
from ....core.cache import ICacheStore
from ....core.utils import parse_enum
from ....core.constants import USER_RATING_TARGET_TYPE_ID
from ....data.models.language import Language
from ....data.models.taxonomy import TaxonomyTerm, TaxonomyRelation, Taxonomy
from ....data.models.user import User, UserExtendedAttribute, UserPresence
from ....data.repository import Repository
from ....schemas.base import ByIdCacheableModel
from ....schemas.enums import Availability, Gender
from ....schemas.responses import BaseResponse
from ....services.ratings import IRatingService

_LOGGER = getLogger(__name__)


class UserProfileQuery(ByIdCacheableModel):
    """Query to fetch profile details of a user."""

    __cache_key__ = f"{User.__name__}:byid:{{0}}:profile:"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 120  # Cache TTL in seconds


class TagModel(BaseResponse):
    """Tag model."""

    id: UniqueId = Field(..., description="Unique identifier of the expertise.")
    name: str = Field(..., description="Name of the expertise.")


class LanguageModel(BaseResponse):
    """Language model."""

    id: UniqueId = Field(..., description="Unique identifier for the language.")
    code: str = Field(..., description="Language code (e.g., 'en', 'hi').")
    title: str = Field(..., description="Display title of the language.")
    alt_title: Optional[str] = Field(
        default=None, description="Localized alternative title."
    )
    icon_text: Optional[str] = Field(
        default=None, description="Text or emoji representation of the language icon."
    )


class ProfileDpModel(BaseResponse):
    """Profile display picture model."""

    id: UniqueId = Field(..., description="Identifier of the profile picture.")
    url: str = Field(..., description="URL of the profile picture.")


class UserProfileResponse(BaseResponse):
    """Response model for user profile details."""

    __language_ids: List[UniqueId] = PrivateAttr(default_factory=list)

    id: UniqueId = Field(..., description="Unique identifier of the user.")
    display_name: str = Field(..., description="Public display name or username.")
    gender: Optional[Gender] = Field(default=None, description="Gender of the user.")
    profile_dp: Optional[ProfileDpModel] = Field(
        default=None, description="Profile display picture details."
    )
    rating: Optional[float] = Field(
        default=None, description="Average rating of the user."
    )
    status: Availability = Field(
        default=Availability.OFFLINE,
        description="Current availability status of the user.",
    )
    last_seen_at: Optional[datetime] = Field(
        default=None,
        description="Heartbeat timestamp; used by TTL index.",
    )
    languages: List[LanguageModel] = Field(
        default_factory=list,
        description="List of languages the user is proficient in.",
    )
    tags: List[TagModel] = Field(
        default_factory=list, description="List of tags associated with the user."
    )

    @property
    def language_ids(self) -> List[UniqueId]:
        """Get list of language IDs associated with the user."""
        return self.__language_ids

    @language_ids.setter
    def language_ids(self, value: List[UniqueId]) -> None:
        """Set list of language IDs associated with the user."""
        self.__language_ids = value


class UserProfileQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        rating_service: IRatingService,
        user_repo: Repository[User],
        user_presence_repo: Repository[UserPresence],
        user_ext_attr_repo: Repository[UserExtendedAttribute],
        language_repo: Repository[Language],
        taxonomy_relation_repo: Repository[TaxonomyRelation],
    ) -> None:
        self.__cache_store = cache_store
        self.__rating_service = rating_service
        self.__user_repo = user_repo
        self.__presence_repo = user_presence_repo
        self.__user_ext_attr_repo = user_ext_attr_repo
        self.__language_repo = language_repo
        self.__taxonomy_relation_repo = taxonomy_relation_repo

    async def handle(self, query: UserProfileQuery) -> UserProfileResponse:
        _LOGGER.info("Handling UserProfileQuery %s", query)
        try:
            cache_key = query.prepare_cache_key(self.__cache_store)
            if not query.bypass_cache:
                if cached := await self.__cache_store.get_async(cache_key):
                    _LOGGER.debug(
                        "Cache hit for UserProfileQuery with key %s", cache_key
                    )
                    return cached

            _LOGGER.debug("Cache miss for UserProfileQuery with key %s", cache_key)

            pipeline = [
                {
                    "$match": {
                        User.F.ID: query.id,
                        User.F.DELETED: False,
                        User.F.IS_ACTIVE: True,
                    }
                },
                {
                    "$project": {
                        User.F.ID: 1,
                        User.F.DISPLAY_NAME: 1,
                        User.F.GENDER_ID: 1,
                    }
                },
                {
                    "$lookup": {
                        "from": UserPresence.__collection__,
                        "localField": User.F.ID,
                        "foreignField": UserPresence.F.USER_ID,
                        "as": "presence",
                    }
                },
                {"$unwind": {"path": "$presence", "preserveNullAndEmptyArrays": True}},
                {
                    "$lookup": {
                        "from": UserExtendedAttribute.__collection__,
                        "localField": User.F.ID,
                        "foreignField": UserExtendedAttribute.F.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    UserExtendedAttribute.F.IS_ACTIVE: True,
                                    UserExtendedAttribute.F.KEY: {
                                        "$in": [
                                            UserExtendedAttribute.Keys.LANGUAGE_ID,
                                            UserExtendedAttribute.Keys.LAST_SEEN_AT,
                                            UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                                        ]
                                    },
                                }
                            }
                        ],
                        "as": "userattributes",
                    }
                },
            ]

            _LOGGER.debug("Executing aggregation pipeline: %s", pipeline)
            cursor = self.__user_repo.get_async_collection().aggregate(pipeline)
            if not (result := next(iter(await cursor.to_list(length=1)), None)):
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail=["No user found with the given ID."],
                )

            if not isinstance(result, dict):
                raise HTTPException(
                    status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=["Invalid data format received from database."],
                )

            response = UserProfileResponse(
                id=result.get(User.F.ID),
                display_name=result.get(User.F.DISPLAY_NAME),
                gender=parse_enum(Gender, result.get(User.F.GENDER_ID), None),
            )

            if presence := self.__presence_repo.to_entity(result.get("presence")):
                response.status = (
                    Availability.BUSY
                    if presence.is_busy
                    else Availability.ONLINE if presence else Availability.OFFLINE
                )
                response.last_seen_at = presence.last_seen_at
                response.rating = presence.user_average_rating

            user_attrs = [
                attr
                for x in result.get("userattributes", [])
                if (attr := self.__user_ext_attr_repo.to_entity(x))
            ]
            for attr in user_attrs:
                if attr.key == UserExtendedAttribute.Keys.LANGUAGE_ID and attr.doc_id:
                    response.language_ids = [attr.doc_id]
                elif attr.key == UserExtendedAttribute.Keys.PROFILE_DP:
                    response.profile_dp = ProfileDpModel(
                        id=UniqueId(attr.external_id),
                        url=attr.text,
                    )
                elif attr.key == UserExtendedAttribute.Keys.LAST_SEEN_AT:
                    response.last_seen_at = attr.date_time

            if response.language_ids:
                cursor = self.__language_repo.get_async_collection().find(
                    {
                        Language.F.ID: {"$in": response.language_ids},
                        Language.F.DELETED: False,
                        Language.F.IS_ACTIVE: True,
                    },
                    {
                        Language.F.ID: 1,
                        Language.F.CODE: 1,
                        Language.F.NAME: 1,
                        Language.F.ALT_NAME: 1,
                        Language.F.ICON_TEXT: 1,
                    },
                )
                async for doc in cursor:
                    if not isinstance(doc, dict):
                        continue

                    response.languages.append(
                        LanguageModel(
                            id=doc.get(Language.F.ID),
                            code=doc.get(Language.F.CODE),
                            title=doc.get(Language.F.NAME),
                            alt_title=doc.get(Language.F.ALT_NAME),
                            icon_text=doc.get(Language.F.ICON_TEXT),
                        )
                    )

            pipeline = [
                {
                    "$match": {
                        TaxonomyRelation.F.DELETED: False,
                        TaxonomyRelation.F.CONTENT_ID: response.id,
                        TaxonomyRelation.F.CONTENT_TYPE: TaxonomyRelation.CT.USER,
                        TaxonomyRelation.F.TAXONOMY_ID: UniqueId(Taxonomy.I.USER_TAG),
                    }
                },
                {
                    "$lookup": {
                        "from": TaxonomyTerm.__collection__,
                        "localField": TaxonomyRelation.F.TAXONOMY_TERM_ID,
                        "foreignField": TaxonomyTerm.F.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    TaxonomyTerm.F.DELETED: False,
                                    TaxonomyTerm.F.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    TaxonomyTerm.F.ID: 1,
                                    TaxonomyTerm.F.NAME: 1,
                                }
                            },
                        ],
                        "as": "term",
                    }
                },
                {"$unwind": "$term"},
                {
                    "$project": {
                        TaxonomyTerm.F.ID: f"$term.{TaxonomyTerm.F.ID}",
                        TaxonomyTerm.F.NAME: f"$term.{TaxonomyTerm.F.NAME}",
                    }
                },
            ]

            _LOGGER.debug("Executing aggregation pipeline for tags: %s", pipeline)
            cursor = self.__taxonomy_relation_repo.get_async_collection().aggregate(
                pipeline
            )
            async for doc in cursor:
                if not isinstance(doc, dict):
                    continue

                response.tags.append(
                    TagModel(
                        id=doc.get(TaxonomyTerm.F.ID),
                        name=doc.get(TaxonomyTerm.F.NAME),
                    )
                )

            rating_map = await self.__rating_service.get_bulk_aggregates(
                target_ids=[response.id],
                target_type_id=UniqueId(USER_RATING_TARGET_TYPE_ID),
                bypass_cache=query.bypass_cache,
            )
            profile_rating = rating_map.get(response.id)
            if profile_rating and (rating_aggregate := profile_rating.aggregate):
                response.rating = rating_aggregate.average_rating

            await self.__cache_store.set_async(cache_key, response)
            return response

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception("Error occurred while handling UserProfileQuery")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An unexpected error occurred. Please try again later.",
                    str(exc),
                ],
            )
