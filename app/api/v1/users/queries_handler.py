from datetime import datetime, timezone
from typing import Optional
from ....db.repository import Repository
from ....models.user import (
    User,
    UserPoliticalParty,
    UserExtendedAttribute,
    ProfileDpJsonModel,
    PosterTemplateConfigJsonModel,
    UserPoliticalPartyTemplateConfig,
)
from ....models.poster import PosterExtendedAttribute, Poster
from ....models.countrystate import CountryState, CountryDistrict
from ....models.appsetting import AppSetting, AppSettingKeys
from ....models.enrollment import Enrollment
from ....models.politicalparty import PoliticalParty
from ....models.subscription import Subscription
from ....models.language import Language
from ....dtos.common import GenericResult
from ....dtos.contexts import RequestContext
from ....core.base import BaseQueryHandler
from ....core.cache import ICacheStore
from ....core.logging import get_logger
from ....core.utils import json_to_type, datetime_now
from ....schemas.responses import (
    LanguageModelResponse,
    PaginatedResponse,
    PaginatedPageInfo,
)
from ....services.language import ILanguageService
from .queries import UserMeQuery, PaginatedProfilePhotosQuery, PaginatedPostersQuery
from .responses import (
    UserMeResponse,
    UserMeTemplateConfig,
    PaginatedProfielDpItem,
    UserMePremiumDetail,
    PaginatedPosterItem,
)
from .mixpanel_tasks import set_user_profile


_LOGGER = get_logger(__name__)


class UserMeQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        user_repo: Repository[User],
        user_attribute_repo: Repository[UserExtendedAttribute],
        user_party_repo: Repository[UserPoliticalParty],
        app_setting_repo: Repository[AppSetting],
        enrollment_repo: Repository[Enrollment],
        subscription_repo: Repository[Subscription],
        language_repo: Repository[Language],
        request_ctx: RequestContext,
        language: ILanguageService,
    ) -> None:
        self._cache_store = cache_store
        self._user_repo = user_repo
        self._user_attribute_repo = user_attribute_repo
        self._user_party_repo = user_party_repo
        self._app_setting_repo = app_setting_repo
        self._enrollment_repo = enrollment_repo
        self._subscription_repo = subscription_repo
        self._language_repo = language_repo
        self._request_ctx = request_ctx
        self._language = language

    async def handle(self, query: UserMeQuery) -> GenericResult[UserMeResponse]:
        _LOGGER.info("Handling UserMeQuery: %s", query)
        try:
            # Check cache first if bypass_cache is not set
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for key: %s", cache_key.key)
                    return GenericResult(succeeded=True, data=response)

            # Fetch user from repository
            pipeline = [
                {
                    "$match": {
                        User.Fields.ID: query.id,
                        User.Fields.IS_ACTIVE: True,
                        User.Fields.DELETED: False,
                    }
                },
                {
                    "$lookup": {
                        "from": UserExtendedAttribute.__collection__,
                        "localField": User.Fields.ID,
                        "foreignField": UserExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                                    "$or": [
                                        {
                                            UserExtendedAttribute.Fields.KEY: {
                                                "$in": [
                                                    UserExtendedAttribute.Keys.DESIGNATION,
                                                    UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                                                    UserExtendedAttribute.Keys.IS_PRIMARY_EMAIL_VERIFIED,
                                                    UserExtendedAttribute.Keys.IS_PRIMARY_PHONE_HAS_WHATSAPP,
                                                    UserExtendedAttribute.Keys.GREETING_TEMPLATE_CONFIG,
                                                    UserExtendedAttribute.Keys.POSTER_CONTENT_EMAIL_ID,
                                                    UserExtendedAttribute.Keys.POSTER_CONTENT_PHONE_NUMBER,
                                                    UserExtendedAttribute.Keys.MIXPANEL_INITIALIZED,
                                                    UserExtendedAttribute.Keys.ACTIVE_LANGUAGE_ID,
                                                ]
                                            }
                                        },
                                        {
                                            UserExtendedAttribute.Fields.GROUP: UserExtendedAttribute.Keys.SocialMedia._GROUP
                                        },
                                    ],
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                },
                {
                    "$lookup": {
                        "from": UserPoliticalParty.__collection__,
                        "localField": User.Fields.ID,
                        "foreignField": UserPoliticalParty.Fields.USER_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                                    UserPoliticalParty.Fields.IS_PRIMARY: True,
                                    UserPoliticalParty.Fields.DELETED: False,
                                }
                            },
                            {
                                "$lookup": {
                                    "from": CountryState.__collection__,
                                    "localField": UserPoliticalParty.Fields.STATE_ID,
                                    "foreignField": CountryState.Fields.ID,
                                    "pipeline": [
                                        {
                                            "$match": {
                                                CountryState.Fields.DELETED: False,
                                                CountryState.Fields.IS_ACTIVE: True,
                                            }
                                        },
                                        {"$project": {CountryState.Fields.NAME: 1}},
                                    ],
                                    "as": "stateData",
                                }
                            },
                            {
                                "$unwind": {
                                    "path": "$stateData",
                                    "preserveNullAndEmptyArrays": False,
                                }
                            },
                            {
                                "$lookup": {
                                    "from": PoliticalParty.__collection__,
                                    "localField": UserPoliticalParty.Fields.PARTY_ID,
                                    "foreignField": PoliticalParty.Fields.ID,
                                    "pipeline": [
                                        {
                                            "$match": {
                                                PoliticalParty.Fields.DELETED: False,
                                                PoliticalParty.Fields.IS_ACTIVE: True,
                                            }
                                        },
                                        {"$project": {PoliticalParty.Fields.NAME: 1}},
                                    ],
                                    "as": "partyData",
                                }
                            },
                            {
                                "$unwind": {
                                    "path": "$partyData",
                                    "preserveNullAndEmptyArrays": True,
                                }
                            },
                            {
                                "$lookup": {
                                    "from": CountryDistrict.__collection__,
                                    "localField": UserPoliticalParty.Fields.DISTRICT_ID,
                                    "foreignField": CountryDistrict.Fields.ID,
                                    "pipeline": [
                                        {
                                            "$match": {
                                                CountryDistrict.Fields.DELETED: False,
                                                CountryDistrict.Fields.IS_ACTIVE: True,
                                            }
                                        },
                                        {"$project": {CountryDistrict.Fields.NAME: 1}},
                                    ],
                                    "as": "districtData",
                                }
                            },
                            {
                                "$unwind": {
                                    "path": "$districtData",
                                    "preserveNullAndEmptyArrays": True,
                                }
                            },
                            {
                                "$project": {
                                    UserPoliticalParty.Fields.STATE_ID: 1,
                                    UserPoliticalParty.Fields.DISTRICT_ID: 1,
                                    UserPoliticalParty.Fields.PARTY_ID: 1,
                                    UserPoliticalParty.Fields.LEADER_IDS: 1,
                                    UserPoliticalParty.Fields.TEMPLATE_CONFIGS: 1,
                                    "stateName": f"$stateData.{CountryState.Fields.NAME}",
                                    "districtName": f"$districtData.{CountryDistrict.Fields.NAME}",
                                    "partyName": f"$partyData.{PoliticalParty.Fields.NAME}",
                                }
                            },
                        ],
                        "as": "politicalData",
                    }
                },
            ]

            _LOGGER.debug("Running aggregation pipeline: %s", pipeline)
            cursor = self._user_repo.get_async_collection().aggregate(pipeline)
            if not (entity := next(iter(await cursor.to_list(None)), None)):
                raise ValueError(
                    f"User with ID[{query.id}] does not exist or is inactive."
                )
            _LOGGER.debug("CreatedAt: %s", entity.get(User.Fields.CREATED_AT))
            response = UserMeResponse(
                id=entity.get(User.Fields.ID),
                display_name=entity.get(User.Fields.DISPLAY_NAME),
                first_name=entity.get(User.Fields.FIRST_NAME),
                last_name=entity.get(User.Fields.LAST_NAME),
                dialcode=entity.get(User.Fields.DIALCODE),
                phone_number=entity.get(User.Fields.PHONE_NUMBER),
                email_id=entity.get(User.Fields.EMAIL_ID),
                created_at=entity.get(User.Fields.CREATED_AT),
            )
            mixpanel_initilized = False
            language_id: Optional[str] = None

            attributes = entity.get("attributes", [])
            _LOGGER.debug(
                "Found %d active extended attributes for user", len(attributes)
            )
            for it in attributes:
                if not (ent := self._user_attribute_repo.to_entity(it)):
                    continue

                if ent.group == UserExtendedAttribute.Keys.SocialMedia._GROUP:
                    match ent.key:
                        case UserExtendedAttribute.Keys.SocialMedia.FACEBOOK:
                            response.social_links.facebook = ent.text
                        case UserExtendedAttribute.Keys.SocialMedia.YOUTUBE:
                            response.social_links.youtube = ent.text
                        case UserExtendedAttribute.Keys.SocialMedia.INSTAGRAM:
                            response.social_links.instagram = ent.text
                        case UserExtendedAttribute.Keys.SocialMedia.TWITTER:
                            response.social_links.twitter = ent.text
                    continue

                match ent.key:
                    case UserExtendedAttribute.Keys.DESIGNATION:
                        response.designation = ent.text
                    case UserExtendedAttribute.Keys.IS_PRIMARY_EMAIL_VERIFIED:
                        response.email_verified = ent.boolean
                    case UserExtendedAttribute.Keys.IS_PRIMARY_PHONE_HAS_WHATSAPP:
                        response.is_whatsapp_active = ent.boolean
                    case UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP:
                        response.profile_dp = ent.text
                        response.profile_dp_id = ent.external_id
                    case (
                        UserExtendedAttribute.Keys.GREETING_TEMPLATE_CONFIG
                    ) if ent.json_val:
                        model = json_to_type(
                            PosterTemplateConfigJsonModel, ent.json_val
                        )
                        response.template_data.greetings = UserMeTemplateConfig(
                            template_id=model.template_id,
                            active_contacts=model.active_contacts,
                            active_details=model.active_details,
                            active_social_links=model.active_social_links,
                        )
                    case UserExtendedAttribute.Keys.POSTER_CONTENT_EMAIL_ID:
                        response.poster_email_id = ent.text
                    case UserExtendedAttribute.Keys.POSTER_CONTENT_PHONE_NUMBER:
                        response.poster_phone_number = ent.text
                    case UserExtendedAttribute.Keys.MIXPANEL_INITIALIZED:
                        mixpanel_initilized = ent.boolean
                    case UserExtendedAttribute.Keys.ACTIVE_LANGUAGE_ID:
                        language_id = ent.text

            if (
                (entities := entity.get("politicalData", []))
                and (political := next(iter(entities), None))
                and isinstance(political, dict)
            ):
                _LOGGER.debug("Political Data: %s", political)
                response.party_data.state_id = political.get(
                    UserPoliticalParty.Fields.STATE_ID
                )
                response.party_data.district_id = political.get(
                    UserPoliticalParty.Fields.DISTRICT_ID
                )
                response.party_data.party_id = political.get(
                    UserPoliticalParty.Fields.PARTY_ID
                )
                response.party_data.leaders_ids = political.get(
                    UserPoliticalParty.Fields.LEADER_IDS, []
                )
                response.party_data.state_name = political.get("stateName")
                response.party_data.district_name = political.get("districtName")
                response.party_data.party_name = political.get("partyName")

                if tconfigs := political.get(
                    UserPoliticalParty.Fields.TEMPLATE_CONFIGS
                ):
                    response.template_data.political = UserMeTemplateConfig(
                        template_id=tconfigs.get(
                            UserPoliticalPartyTemplateConfig.Fields.TEMPLATE_ID
                        ),
                        active_contacts=tconfigs.get(
                            UserPoliticalPartyTemplateConfig.Fields.ACTIVE_CONTACTS
                        ),
                        active_details=tconfigs.get(
                            UserPoliticalPartyTemplateConfig.Fields.ACTIVE_DETAILS
                        ),
                        active_social_links=tconfigs.get(
                            UserPoliticalPartyTemplateConfig.Fields.ACTIVE_SOCIAL_LINKS
                        ),
                    )

            # Query premium details
            dtnow = datetime_now()
            pipeline = [
                # 1. Match only relevant active app settings
                {
                    "$match": {
                        AppSetting.Fields.SETTING_KEY: {
                            "$in": [
                                AppSettingKeys.ANDROID_PREMIUM_ACTIVE,
                                AppSettingKeys.ANDROID_PREMIUM_PRODUCT_ID,
                            ]
                        },
                        AppSetting.Fields.DELETED: False,
                        AppSetting.Fields.IS_ACTIVE: True,
                    }
                },
                # 2. Group into a single document to extract both values
                {
                    "$group": {
                        "_id": None,
                        "premiumActive": {
                            "$max": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            f"${AppSetting.Fields.SETTING_KEY}",
                                            AppSettingKeys.ANDROID_PREMIUM_ACTIVE,
                                        ]
                                    },
                                    {"$toBool": f"${AppSetting.Fields.SETTING_VALUE}"},
                                    False,
                                ]
                            }
                        },
                        "productId": {
                            "$max": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            f"${AppSetting.Fields.SETTING_KEY}",
                                            AppSettingKeys.ANDROID_PREMIUM_PRODUCT_ID,
                                        ]
                                    },
                                    f"${AppSetting.Fields.SETTING_VALUE}",
                                    None,
                                ]
                            }
                        },
                    }
                },
                # 3. Only proceed if premium is active and product_id exists
                {
                    "$match": {
                        "premiumActive": True,
                        "productId": {"$ne": None},
                    }
                },
                # 4. Lookup enrollment with matching user, product and active flags
                {
                    "$lookup": {
                        "from": Enrollment.__collection__,
                        "localField": "productId",
                        "foreignField": Enrollment.Fields.PRODUCT_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    Enrollment.Fields.USER_ID: query.id,
                                    Enrollment.Fields.IS_ACTIVE: True,
                                    Enrollment.Fields.DELETED: False,
                                    "$or": [
                                        {
                                            "$or": [
                                                {
                                                    Enrollment.Fields.EXPIRED_AT: {
                                                        "$exists": False
                                                    },
                                                },
                                                {
                                                    Enrollment.Fields.EXPIRED_AT: {
                                                        "$gte": dtnow
                                                    },
                                                },
                                            ]
                                        },
                                        {
                                            "$and": [
                                                {
                                                    Enrollment.Fields.EXPIRED_AT: {
                                                        "$lt": dtnow
                                                    }
                                                },
                                                {
                                                    Enrollment.Fields.BUFFER_EXPIRED_AT: {
                                                        "$exists": True,
                                                        "$gte": dtnow,
                                                    }
                                                },
                                            ]
                                        },
                                    ],
                                }
                            },
                            {"$sort": {Enrollment.Fields.CREATED_AT: 1}},
                            {"$limit": 1},
                        ],
                        "as": "enrollments",
                    }
                },
                # 5. Project the result with a flag and detail if enrollment exists
                {
                    "$project": {
                        "_id": 0,
                        "hasPremiumPlan": {"$gt": [{"$size": "$enrollments"}, 0]},
                        "premiumDetails": {"$arrayElemAt": ["$enrollments", 0]},
                    }
                },
            ]

            _LOGGER.debug("Running aggregation pipeline: %s", pipeline)
            cursor = self._app_setting_repo.get_async_collection().aggregate(pipeline)
            if premium := next(iter(await cursor.to_list(None)), None):
                _LOGGER.debug("Premium Data: %s", premium)
                response.has_premium_plan = premium.get("hasPremiumPlan", False)
                if response.has_premium_plan and (
                    enrollment := self._enrollment_repo.to_entity(
                        premium.get("premiumDetails", {})
                    )
                ):
                    response.premium_details = UserMePremiumDetail.from_entity(
                        enrollment
                    )
                    subscription = await self._subscription_repo.get_by_id_async(
                        enrollment.subscription_id
                    )
                    response.premium_details.subscription_status = (
                        subscription.status 
                        if subscription 
                        else None
                    )
                    

            if not mixpanel_initilized:
                self.tasks.add_task(
                    set_user_profile, response, self._request_ctx.device_id
                )

            if (
                language_id
                and (
                    lang_result := await self._language.get_language(
                        id=language_id, bypass_cache=query.bypass_cache
                    )
                )
                and lang_result.succeeded
                and lang_result.data is not None
            ):
                response.language = LanguageModelResponse(
                    id=language_id,
                    code=lang_result.data.code,
                    title=lang_result.data.name,
                    alt_title=lang_result.data.alt_name,
                )

            await self._cache_store.set_async(cache_key, response)
            return GenericResult(succeeded=True, data=response)

        except Exception as e:
            _LOGGER.exception("Failed to handle UserMeQuery")
            return GenericResult.fail(
                [f"Error retrieving details for user with ID[{query.id}]", str(e)]
            )


class PaginatedProfilePhotosQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._cache_store = cache_store
        self._user_attribute_repo = user_attribute_repo

    async def handle(
        self, query: PaginatedProfilePhotosQuery
    ) -> GenericResult[PaginatedResponse[PaginatedProfielDpItem]]:
        try:
            # Check cache first if bypass_cache is not set
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if items := await self._cache_store.get_async(cache_key):
                    return GenericResult(
                        succeeded=True,
                        data=PaginatedResponse.success(items, PaginatedPageInfo),
                    )
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            cursor = (
                user_attribute_coll.find(
                    {
                        UserExtendedAttribute.Fields.IS_ACTIVE: True,
                        UserExtendedAttribute.Fields.ENTITY_ID: query.id,
                        UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.PROFILE_DP,
                    },
                    {
                        UserExtendedAttribute.Fields.ID: 1,
                        UserExtendedAttribute.Fields.JSON_VAL: 1,
                        UserExtendedAttribute.Fields.CREATED_AT: 1,
                    },
                )
                .sort([(UserExtendedAttribute.Fields.CREATED_AT, -1)])
                .skip(query.skip)
                .limit(query.page_size)
            )

            entities = await cursor.to_list()
            if not entities:
                return GenericResult(
                    succeeded=True, data=PaginatedResponse.empty(PaginatedPageInfo)
                )

            items = []
            for ent in entities:
                json_val = ent.get(UserExtendedAttribute.Fields.JSON_VAL)
                if not json_val or not json_val.strip():
                    continue

                photo = json_to_type(ProfileDpJsonModel, json_val)
                model = PaginatedProfielDpItem(
                    id=ent.get(UserExtendedAttribute.Fields.ID),
                    url=photo.image_url,
                    is_bg_removed=photo.is_bg_removed,
                    bg_color=photo.bg_color,
                    created_at=ent.get(UserExtendedAttribute.Fields.CREATED_AT),
                )
                items.append(model)

            await query.remove_on_bypass_async(self._cache_store)
            await self._cache_store.set_async(cache_key, items)
            return GenericResult(
                succeeded=True, data=PaginatedResponse.success(items, PaginatedPageInfo)
            )
        except Exception as e:
            _LOGGER.exception("Failed to handle PaginatedProfilePhotosQuery")
            return GenericResult.fail(
                ["Failed to get profile photos, please try again later.", str(e)]
            )


class PaginatedPostersQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        poster_repo: Repository[Poster],
    ) -> None:
        self._cache_store = cache_store
        self._poster_repo = poster_repo

    async def handle(
        self, query: PaginatedPostersQuery
    ) -> GenericResult[PaginatedResponse[PaginatedPosterItem]]:
        try:
            # Check cache first if bypass_cache is not set
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if items := await self._cache_store.get_async(cache_key):
                    return GenericResult(
                        succeeded=True,
                        data=PaginatedResponse.success(items, PaginatedPageInfo),
                    )

            datetime_now = datetime.now(timezone.utc)
            pipeline = [
                {
                    "$match": {
                        Poster.Fields.IS_ACTIVE: True,
                        Poster.Fields.DELETED: False,
                        Poster.Fields.CREATED_BY: query.id,
                        Poster.Fields.IS_PUBLISHED: True,
                        Poster.Fields.IS_PRIVATE: True,
                        Poster.Fields.PUBLISHED_AT: {
                            "$exists": True,
                            "$lte": datetime_now,
                        },
                    }
                },
                {
                    "$lookup": {
                        "from": PosterExtendedAttribute.__collection__,
                        "let": {"posterId": f"${Poster.Fields.ID}"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$and": [
                                            {
                                                "$eq": [
                                                    f"${PosterExtendedAttribute.Fields.ENTITY_ID}",
                                                    "$$posterId",
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    f"${PosterExtendedAttribute.Fields.KEY}",
                                                    PosterExtendedAttribute.Keys.THUMBNAIL_URL,
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    f"${PosterExtendedAttribute.Fields.IS_ACTIVE}",
                                                    True,
                                                ]
                                            },
                                        ]
                                    }
                                }
                            },
                            {
                                "$project": {
                                    PosterExtendedAttribute.Fields.ID: 1,
                                    PosterExtendedAttribute.Fields.KEY: 1,
                                    PosterExtendedAttribute.Fields.TEXT: 1,
                                }
                            },
                        ],
                        "as": "attributes",
                    }
                },
                {"$sort": {Poster.Fields.PUBLISHED_AT: -1}},
                {"$skip": query.skip},
                {"$limit": query.page_size},
                {
                    "$project": {
                        Poster.Fields.ID: 1,
                        Poster.Fields.TITLE: 1,
                        Poster.Fields.CREATED_AT: 1,
                        Poster.Fields.MODIFIED_AT: 1,
                        "attributes": 1,
                    }
                },
            ]

            cursor = self._poster_repo.get_async_collection().aggregate(pipeline)
            entities = await cursor.to_list()
            if not entities:
                return GenericResult(
                    succeeded=True, data=PaginatedResponse.empty(PaginatedPageInfo)
                )

            items = []
            for ent in entities:
                thumb_attr = next(
                    (
                        x
                        for x in ent.get("attributes", [])
                        if x.get(PosterExtendedAttribute.Fields.KEY)
                        == PosterExtendedAttribute.Keys.THUMBNAIL_URL
                    ),
                    None,
                )

                if not thumb_attr or not thumb_attr.get(
                    PosterExtendedAttribute.Fields.TEXT
                ):
                    continue

                model = PaginatedPosterItem(
                    id=ent.get(Poster.Fields.ID),
                    title=ent.get(Poster.Fields.TITLE),
                    created_at=ent.get(Poster.Fields.CREATED_AT),
                    modified_at=ent.get(Poster.Fields.MODIFIED_AT),
                    thumbnail_url=thumb_attr.get(PosterExtendedAttribute.Fields.TEXT),
                )
                items.append(model)

            await query.remove_on_bypass_async(self._cache_store)
            await self._cache_store.set_async(cache_key, items)
            return GenericResult(
                succeeded=True, data=PaginatedResponse.success(items, PaginatedPageInfo)
            )
        except Exception as e:
            return GenericResult.fail(
                [
                    "Unable to fetch posters at the moment. Please try again shortly.",
                    str(e),
                ]
            )
