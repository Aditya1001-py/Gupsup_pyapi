from datetime import datetime
from typing import List, Optional, Dict
from bson import ObjectId
from fastapi import HTTPException
from pydantic import Field, PrivateAttr
from logging import getLogger
from asyncio import gather as asyncio_gather
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR, HTTP_400_BAD_REQUEST

from ....core.cache import ICacheStore
from ....core.utils import parse_enum
from ....core.base import UniqueId, BaseQueryHandler
from ....schemas.enums import Gender
from ....schemas.queries import ByIdCacheableQuery
from ....schemas.responses import BaseResponse, CountryPhoneModel
from ....data.repository import Repository
from ....data.models.language import Language
from ....data.models.user import User, UserExtendedAttribute, UserSignupStage, UserLogin
from ....data.models.expert import Expert, ExpertOnboardingStage
from ....data.models.taxonomy import TaxonomyTerm, Taxonomy, TaxonomyRelation


_LOGGER = getLogger(__name__)


class MeQuery(ByIdCacheableQuery):
    """Query model for retrieving user information."""

    __cache_key__ = f"{User.__name__}:byid:{{0}}:me"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 1 * 60 * 60
        self.add_cache_prefix(f"{User.__name__}:byid:{{0}}")


class LanguageModel(BaseResponse):
    """Selected Language item for user profile."""

    id: UniqueId = Field(..., description="Unique identifier for the language.")
    code: str = Field(..., description="Language code (e.g., 'en', 'hi').")
    title: str = Field(..., description="Display title of the language.")
    alt_title: Optional[str] = Field(
        default=None, description="Localized alternative title."
    )
    icon_text: Optional[str] = Field(
        default=None, description="Text or emoji representation of the language icon."
    )


class PremiumModel(BaseResponse):
    """Model for user's premium subscription details."""

    product_id: UniqueId = Field(..., description="Identifier of the premium product.")
    product_name: str = Field(..., description="Name of the premium product.")
    plan_id: UniqueId = Field(..., description="Identifier of the premium plan.")
    plan_name: str = Field(..., description="Name of the premium plan.")
    trial_plan_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the trial plan if applicable."
    )
    trial_plan_name: Optional[str] = Field(
        default=None, description="Name of the trial plan if applicable."
    )
    subscribed_at: datetime = Field(
        ..., description="Timestamp when the premium subscription started."
    )
    expires_at: Optional[datetime] = Field(
        default=None, description="Expiration timestamp of the premium subscription."
    )


class ProfileDp(BaseResponse):
    """Model for user's profile display picture."""

    id: UniqueId = Field(..., description="Unique identifier of the profile picture.")
    url: str = Field(..., description="URL of the profile picture.")


class ExpertExpertise(BaseResponse):
    """Model for expert user's area of expertise."""

    id: UniqueId = Field(..., description="Unique identifier of the expertise area.")
    name: str = Field(..., description="Name of the expertise area.")


class ExpertDetail(BaseResponse):
    """Model for expert user details."""

    __language_ids: List[UniqueId] = PrivateAttr(default_factory=list)

    id: UniqueId = Field(..., description="Unique identifier of the expert profile.")
    verified: bool = Field(
        default=False, description="Indicates if the expert is verified."
    )
    is_online: bool = Field(
        default=False, description="Indicates if the expert is currently online."
    )
    sample_voice_url: Optional[str] = Field(
        default=None, description="URL of the expert's sample voice recording."
    )
    languages: List[LanguageModel] = Field(
        default_factory=list,
        description="List of languages the expert is proficient in.",
    )
    expertises: List[ExpertExpertise] = Field(
        default_factory=list,
        description="List of expertise areas for the expert user.",
    )

    @property
    def language_ids(self) -> List[UniqueId]:
        """Returns the list of language IDs associated with the expert."""
        return self.__language_ids

    @language_ids.setter
    def language_ids(self, ids: List[UniqueId]):
        self.__language_ids = ids


class MeQueryResponse(BaseResponse):
    """Response model for user information."""

    id: UniqueId = Field(..., description="Unique identifier of the user.")
    display_name: str = Field(..., description="Full name displayed for the user.")
    phone_country: Optional[CountryPhoneModel] = Field(
        default=None,
        description="Country information associated with the user's phone number.",
    )
    phone_number: Optional[str] = Field(
        default=None, description="Phone number of the user."
    )
    phone_number_update_enabled: bool = Field(
        default=True,
        description="Indicates if the user can update their phone number.",
    )
    email_id: Optional[str] = Field(
        default=None, description="Email address of the user."
    )
    email_id_update_enabled: bool = Field(
        default=True,
        description="Indicates if the user can update their email address.",
    )
    gender: Optional[Gender] = Field(default=None, description="Gender of the user.")
    profile_dp: Optional[ProfileDp] = Field(
        default=None, description="Profile display picture of the user."
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the user account was created."
    )
    has_premium: bool = Field(
        default=False, description="Indicates if the user has a premium subscription."
    )
    premium_detail: Optional[PremiumModel] = Field(
        default=None, description="Details of the user's premium subscription."
    )
    signup_stage: UserSignupStage = Field(
        ...,
        description="Current signup stage of the user.",
    )
    language: Optional[LanguageModel] = Field(
        default=None, description="Preferred language of the user."
    )
    is_expert: bool = Field(
        default=False, description="Indicates if the user is registered as an expert."
    )
    expert_detail: Optional[ExpertDetail] = Field(
        default=None, description="Details of the expert user."
    )


class MeQueryHandler(BaseQueryHandler):

    def __init__(
        self,
        cache_store: ICacheStore,
        user_repo: Repository[User],
        user_login_repo: Repository[UserLogin],
        user_attribute_repo: Repository[UserExtendedAttribute],
        languge_repo: Repository[Language],
        taxonomy_relation_repo: Repository[TaxonomyRelation],
    ) -> None:
        self.__cache_store = cache_store
        self.__user_repo = user_repo
        self.__user_login_repo = user_login_repo
        self.__user_attribute_repo = user_attribute_repo
        self.__language_repo = languge_repo
        self.__taxonomy_relation_repo = taxonomy_relation_repo

    async def __get_languages(
        self, language_ids: List[UniqueId]
    ) -> Dict[UniqueId, LanguageModel]:
        """Fetches and maps languages for the given language IDs."""
        if not language_ids:
            return {}

        cursor = self.__language_repo.get_async_collection().find(
            {
                Language.F.DELETED: False,
                Language.F.IS_ACTIVE: True,
                Language.F.ID: {"$in": list(language_ids)},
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
                id=lid,
                title=entity.get(Language.F.NAME),
                code=entity.get(Language.F.CODE),
                alt_title=entity.get(Language.F.ALT_NAME),
                icon_text=entity.get(Language.F.ICON_TEXT),
            )

        return language_map

    async def __get_expertises(
        self, expert_id: Optional[UniqueId] = None
    ) -> List[ExpertExpertise]:
        """Fetches expertises for the given expert using a single pipeline."""
        if not expert_id:
            return []

        pipeline = [
            {
                "$match": {
                    TaxonomyRelation.F.DELETED: False,
                    TaxonomyRelation.F.CONTENT_TYPE: TaxonomyRelation.CT.EXPERT,
                    TaxonomyRelation.F.CONTENT_ID: expert_id,
                    TaxonomyRelation.F.TAXONOMY_ID: UniqueId(
                        Taxonomy.I.EXPERT_EXPERTISE
                    ),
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
            {"$replaceRoot": {"newRoot": "$term"}},
        ]

        cursor = self.__taxonomy_relation_repo.get_async_collection().aggregate(
            pipeline
        )

        expertises: List[ExpertExpertise] = []
        async for doc in cursor:
            if isinstance(doc, dict):
                expertises.append(
                    ExpertExpertise(
                        id=doc.get(TaxonomyTerm.F.ID),
                        name=doc.get(TaxonomyTerm.F.NAME),
                    )
                )

        return expertises

    async def __get_provider_keys(self, user_id: UniqueId) -> set:
        """Fetches provider keys for the given user."""
        cursor = self.__user_login_repo.get_async_collection().find(
            {UserLogin.F.USER_ID: user_id, UserLogin.F.DELETED: False},
            {UserLogin.F.ID: 1, UserLogin.F.PROVIDER_KEY: 1},
        )
        return set(
            [
                pk
                for x in (await cursor.to_list(None) or [])
                if isinstance(x, dict) and (pk := x.get(UserLogin.F.PROVIDER_KEY))
            ]
        )

    async def handle(self, query: MeQuery) -> MeQueryResponse:
        _LOGGER.info("Handling MeQuery: %s", query)

        try:
            cache_key = query.prepare_cache_key(self.__cache_store)
            if not query.bypass_cache:
                if response := await self.__cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for MeQuery: %s", cache_key)
                    return response

            _LOGGER.debug("Cache miss for MeQuery: %s", cache_key)

            user_id = ObjectId(query.id)
            pipeline = [
                {
                    "$match": {
                        User.F.DELETED: False,
                        User.F.IS_ACTIVE: True,
                        User.F.ID: user_id,
                    }
                },
                {
                    "$project": {
                        User.F.ID: 1,
                        User.F.DISPLAY_NAME: 1,
                        User.F.DIALCODE: 1,
                        User.F.PHONE_NUMBER: 1,
                        User.F.EMAIL_ID: 1,
                        User.F.CREATED_AT: 1,
                        User.F.GENDER_ID: 1,
                    }
                },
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
                                            UserExtendedAttribute.Keys.SIGNUP_STAGE,
                                            UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                                            UserExtendedAttribute.Keys.LANGUAGE_ID,
                                        ]
                                    },
                                }
                            }
                        ],
                        "as": "Attributes",
                    }
                },
                {
                    "$lookup": {
                        "from": Expert.__collection__,
                        "localField": User.F.ID,
                        "foreignField": Expert.F.USER_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    Expert.F.DELETED: False,
                                    Expert.F.IS_ACTIVE: True,
                                    Expert.F.IS_BLOCKED: False,
                                }
                            },
                            {
                                "$project": {
                                    Expert.F.ID: 1,
                                    Expert.F.IS_VERIFIED: 1,
                                    Expert.F.IS_ONLINE: 1,
                                    Expert.F.SAMPLE_VOICE_URL: 1,
                                    Expert.F.LANGUAGE_IDS: 1,
                                    Expert.F.ONBOARDING_STAGE_ID: 1,
                                }
                            },
                        ],
                        "as": "ExpertData",
                    }
                },
            ]

            _LOGGER.debug(
                "Executing user aggregation pipeline for MeQuery. %s", pipeline
            )
            cursor = self.__user_repo.get_async_collection().aggregate(pipeline)
            if not (user_doc := next(iter(await cursor.to_list(length=1)), None)):
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail=[
                        "User profile not found. Please check your account status.",
                        f"Technical: User not found or inactive with id: {query.id}",
                    ],
                )

            if not isinstance(user_doc, dict):
                raise HTTPException(
                    status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=[
                        "Unable to retrieve user profile. Please try again.",
                        "Technical: Invalid user data structure retrieved from database.",
                    ],
                )

            _LOGGER.debug("User document retrieved: %s", user_doc)
            attributes = [
                attr_entity
                for attr in user_doc.get("Attributes", [])
                if (attr_entity := self.__user_attribute_repo.to_entity(attr))
            ]
            _LOGGER.debug("User attributes retrieved: %s", len(attributes))

            response = MeQueryResponse(
                id=user_doc.get(User.F.ID),
                display_name=user_doc.get(User.F.DISPLAY_NAME, "N/A"),
                phone_number=user_doc.get(User.F.PHONE_NUMBER),
                email_id=user_doc.get(User.F.EMAIL_ID),
                created_at=user_doc.get(User.F.CREATED_AT),
                signup_stage=next(
                    (
                        UserSignupStage(attr.integer)
                        for attr in attributes
                        if attr.key == UserExtendedAttribute.Keys.SIGNUP_STAGE
                        and attr.integer is not None
                    ),
                    UserSignupStage.STARTED,
                ),
                profile_dp=next(
                    (
                        ProfileDp(id=attr.external_id, url=attr.text)
                        for attr in attributes
                        if attr.key == UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP
                        and attr.text is not None
                    ),
                    None,
                ),
                gender=parse_enum(
                    enum_cls=Gender,
                    val=user_doc.get(User.F.GENDER_ID),
                    fallback=None,
                ),
            )
            _LOGGER.debug("User signup stage determined: %s", response.signup_stage)

            language_id = next(
                (
                    attr.doc_id
                    for attr in attributes
                    if attr.key == UserExtendedAttribute.Keys.LANGUAGE_ID
                    and attr.doc_id is not None
                ),
                None,
            )
            language_ids = set([language_id]) if language_id else set()

            expert_doc = next(iter(user_doc.get("ExpertData", [])), None)
            if expert_doc and isinstance(expert_doc, dict):
                expert_lang_ids = [
                    UniqueId(x) for x in expert_doc.get(Expert.F.LANGUAGE_IDS, [])
                ]
                language_ids.update(expert_lang_ids)

                response.is_expert = (
                    parse_enum(
                        enum_cls=ExpertOnboardingStage,
                        val=expert_doc.get(Expert.F.ONBOARDING_STAGE_ID),
                        fallback=ExpertOnboardingStage.VERIFICATION,
                    )
                    == ExpertOnboardingStage.COMPLETED
                )
                response.expert_detail = ExpertDetail(
                    id=UniqueId(expert_doc.get(Expert.F.ID)),
                    verified=expert_doc.get(Expert.F.IS_VERIFIED, False),
                    is_online=expert_doc.get(Expert.F.IS_ONLINE, False),
                    sample_voice_url=expert_doc.get(Expert.F.SAMPLE_VOICE_URL),
                )
                response.expert_detail.language_ids = expert_lang_ids

            language_map, expertises, provider_keys = await asyncio_gather(
                self.__get_languages(list(language_ids)),
                self.__get_expertises(
                    expert_doc.get(Expert.F.ID) if expert_doc else None
                ),
                self.__get_provider_keys(user_id),
                return_exceptions=True,
            )

            if isinstance(language_map, BaseException):
                _LOGGER.exception("Error fetching languages")
                raise language_map

            if isinstance(expertises, BaseException):
                _LOGGER.exception("Error fetching expertises")
                raise expertises

            if isinstance(provider_keys, BaseException):
                _LOGGER.exception("Error fetching provider keys")
                raise provider_keys

            response.language = language_map.get(language_id) if language_id else None
            _LOGGER.debug("User language determined: %s", response.language)

            if response.expert_detail:
                response.expert_detail.languages = [
                    language_map[x]
                    for x in response.expert_detail.language_ids
                    if x in language_map
                ]
                response.expert_detail.expertises = expertises
                _LOGGER.debug("Expert detail populated: %s", response.expert_detail)

            if response.phone_number and response.phone_number.strip():
                if not (dialcode := user_doc.get(User.F.DIALCODE)):
                    raise HTTPException(
                        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=[
                            "Phone number configuration error. Please contact support.",
                            f"Technical: Dialcode missing for user {response.id} with phone number.",
                        ],
                    )
                response.phone_country = CountryPhoneModel.default().model_copy(
                    update={"dialcode": dialcode}
                )

            if response.phone_number and response.phone_country:
                phonekey = f"{response.phone_country.dialcode.lstrip('+')}{response.phone_number}"
                response.phone_number_update_enabled = phonekey not in provider_keys

            if response.email_id and response.email_id.strip():
                response.email_id_update_enabled = (
                    response.email_id not in provider_keys
                )

            await self.__cache_store.set_async(cache_key, response)
            return response

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception("Error handling MeQuery: %s", exc)
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "Unable to load user profile. Please try again later.",
                    f"Technical: {type(exc).__name__} - {str(exc)}",
                ],
            )
