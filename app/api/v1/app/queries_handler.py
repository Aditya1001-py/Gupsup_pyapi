from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from ....db.repository import Repository
from ....models.appsetting import (
    AppSetting,
    AppSettingKeys,
    AppTabJsonModel,
    SocialLinkJsonModel,
    SupportNumberJsonModel,
    DialogModel,
)
from ....models.category import (
    Category,
    CategoryType,
    CategoryExtendedAttribute,
    PosterCategoryVisibilityRuleType,
    PosterCategoryVisibilityRuleModel,
)
from ....models.poster import (
    PosterTemplate,
    PosterTemplateType,
    PosterTemplateCategory,
)
from ....dtos.common import GenericResult
from ....dtos.contexts import RequestContext
from ....core.base import BaseQueryHandler
from ....core.logging import get_logger
from ....core.cache import ICacheStore
from ....core.utils import json_to_type, parse_enum, parse_bool, parse_int, datetime_now
from .queries import ConfigurationQuery
from .responses import (
    SocialLink,
    SupportNumber,
    AppBottomTab,
    AppBottomTabCategory,
    ConfigurationResponse,
    DialogItem,
)

_LOGGER = get_logger(__name__)


@dataclass
class _AppTabCategory:
    id: str
    title: str
    order: int = 0
    is_political: bool = False
    title_html: Optional[str] = None
    template_ids: List[str] = field(default_factory=list)
    template_category_ids: List[str] = field(default_factory=list)


class ConfigurationQueryHandler(BaseQueryHandler):

    def __init__(
        self,
        request_ctx: RequestContext,
        cache_store: ICacheStore,
        setting_repo: Repository[AppSetting],
        category_repo: Repository[Category],
        poster_template_repo: Repository[PosterTemplate],
        poster_template_category_repo: Repository[PosterTemplateCategory],
    ) -> None:
        self._request_ctx = request_ctx
        self._cache_store = cache_store
        self._setting_repo = setting_repo
        self._category_repo = category_repo
        self._poster_template_repo = poster_template_repo
        self._poster_template_category_repo = poster_template_category_repo

    async def handle(
        self, query: ConfigurationQuery
    ) -> GenericResult[ConfigurationResponse]:
        _LOGGER.debug("Started handling ConfigurationQuery: %s", query)
        try:

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if configs := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for key: %s", cache_key.key)
                    return GenericResult(succeeded=True, data=configs)

            dtnow = datetime_now()
            current_weekday = dtnow.strftime("%A")
            setting_keys = [
                AppSettingKeys.ABOUT_US_URL,
                AppSettingKeys.COPYRIGHT_TEXT,
                AppSettingKeys.SUPPORT_NUMBER,
                AppSettingKeys.PRIVACY_POLICY_URL,
                AppSettingKeys.REFUND_POLICY_URL,
                AppSettingKeys.TERMS_CONDITIONS_URL,
                AppSettingKeys.SHARE_APP_IMAGE,
                AppSettingKeys.SHARE_APP_TEXT,
                AppSettingKeys.ANDROID_PREMIUM_PRODUCT_ID,
                AppSettingKeys.ANDROID_GREETING_TAB_CATEGORY_COUNT_LIMIT,
                AppSettingKeys.ANDROID_GREETING_TAB_CATEGORY_LINE_LIMIT,
                AppSettingKeys.ANDROID_ADMOB_ACTIVE,
                AppSettingKeys.ANDROID_PREMIUM_ACTIVE,
                AppSettingKeys.SHOW_PAYMENT_CAROUSEL,
                AppSettingKeys.PAYMENT_CAROUSEL_INDEX,
                AppSettingKeys.PAYMENT_CAROUSEL_IMAGE,
                AppSettingKeys.ANDROID_HOME_DIALOG,
                AppSettingKeys.ANDROID_MIN_APP_VERSION,
                AppSettingKeys.ANDROID_APP_UPDATE_URL,
                AppSettingKeys.ANDROID_SHOW_APP_UPDATE_DIALOG,
                AppSettingKeys.ANDROID_TRIAL_CONFIRM_DIALOG,
            ]
            setting_groups = [
                AppSettingKeys.AppTabs._GROUP,
                AppSettingKeys.SocialLinks._GROUP,
            ]

            _LOGGER.debug(
                "Fetching settings with keys: %s and groups: %s",
                setting_keys,
                setting_groups,
            )
            query_conditions = [
                {AppSetting.Fields.SETTING_KEY: {"$in": setting_keys}},
                {AppSetting.Fields.SETTING_GROUP: {"$in": setting_groups}},
            ]
            cursor = self._setting_repo.get_async_collection().find(
                {
                    "$or": query_conditions,
                    AppSetting.Fields.DELETED: False,
                    AppSetting.Fields.IS_ACTIVE: True,
                },
                {
                    AppSetting.Fields.ID: 1,
                    AppSetting.Fields.SETTING_KEY: 1,
                    AppSetting.Fields.SETTING_GROUP: 1,
                    AppSetting.Fields.SETTING_VALUE: 1,
                    AppSetting.Fields.ENVIRONMENT_TYPE_ID: 1,
                    AppSetting.Fields.EXTERNAL_ID: 1,
                },
            )
            entities = await cursor.to_list(None)
            _LOGGER.debug("Fetched %d app setting records", len(entities))

            configs = ConfigurationResponse()

            multi_value_groups = {
                AppSettingKeys.AppTabs._GROUP: False,
                AppSettingKeys.SocialLinks._GROUP: False,
            }
            processed_settings = {}  # Single-value settings
            processed_list_settings = {key: [] for key in multi_value_groups}
            processed_support_numbers = []
            payment_carousel_images = []
            home_screen_dialog_dict: Dict[str, Tuple[bool, str]] = {}

            for ent in entities:
                external_id = ent.get(AppSetting.Fields.EXTERNAL_ID)
                setting_key = ent.get(AppSetting.Fields.SETTING_KEY)
                setting_value = ent.get(AppSetting.Fields.SETTING_VALUE, "").strip()
                setting_group = ent.get(AppSetting.Fields.SETTING_GROUP)

                is_external = bool(external_id) and (
                    self._request_ctx.package_name == str(external_id).strip()
                )

                # Track if a multi-value group has external values
                if setting_group in multi_value_groups and is_external:
                    multi_value_groups[setting_group] = True

                # Store multi-value settings using setting_group
                if setting_group in multi_value_groups:
                    processed_list_settings[setting_group].append(
                        (is_external, setting_value)
                    )
                    continue

                # Store support numbers separately
                if setting_key == AppSettingKeys.SUPPORT_NUMBER:
                    processed_support_numbers.append((is_external, setting_value))
                    continue

                # Store payment image separately
                if setting_key == AppSettingKeys.PAYMENT_CAROUSEL_IMAGE:
                    payment_carousel_images.append((is_external, setting_value))
                    continue

                # Store dialog separately
                if setting_key == AppSettingKeys.ANDROID_HOME_DIALOG:
                    home_screen_dialog_dict[ent.get(AppSetting.Fields.ID)] = (
                        is_external,
                        setting_value,
                    )
                    continue

                # Store single-value settings as (is_external, value) tuples
                if setting_key not in processed_settings or is_external:
                    processed_settings[setting_key] = (is_external, setting_value)

            # Assign single-value settings, prioritizing external values
            configs.about_us_url = processed_settings.get(
                AppSettingKeys.ABOUT_US_URL, (False, "")
            )[1]
            configs.copyright_text = processed_settings.get(
                AppSettingKeys.COPYRIGHT_TEXT, (False, "")
            )[1]
            configs.terms_conditions_url = processed_settings.get(
                AppSettingKeys.TERMS_CONDITIONS_URL, (False, "")
            )[1]
            configs.privacy_policy_url = processed_settings.get(
                AppSettingKeys.PRIVACY_POLICY_URL, (False, "")
            )[1]
            configs.refund_policy_url = processed_settings.get(
                AppSettingKeys.REFUND_POLICY_URL, (False, "")
            )[1]
            configs.share_app_image_url = processed_settings.get(
                AppSettingKeys.SHARE_APP_IMAGE, (False, "")
            )[1]
            configs.share_app_text = processed_settings.get(
                AppSettingKeys.SHARE_APP_TEXT, (False, "")
            )[1]
            configs.premium_product_id = processed_settings.get(
                AppSettingKeys.ANDROID_PREMIUM_PRODUCT_ID, (False, "")
            )[1]
            configs.greeting_category_line_count = parse_int(
                processed_settings.get(
                    AppSettingKeys.ANDROID_GREETING_TAB_CATEGORY_LINE_LIMIT, (False, 4)
                )[1]
            )
            configs.greeting_category_top_most_limit = parse_int(
                processed_settings.get(
                    AppSettingKeys.ANDROID_GREETING_TAB_CATEGORY_COUNT_LIMIT,
                    (False, 10),
                )[1]
            )
            configs.is_premium_active = parse_bool(
                processed_settings.get(
                    AppSettingKeys.ANDROID_PREMIUM_ACTIVE, (False, False)
                )[1]
            )
            configs.is_admob_active = parse_bool(
                processed_settings.get(
                    AppSettingKeys.ANDROID_ADMOB_ACTIVE, (False, False)
                )[1]
            )
            configs.show_payment_carousel = parse_bool(
                processed_settings.get(
                    AppSettingKeys.SHOW_PAYMENT_CAROUSEL, (False, True)
                )[1]
            )
            
            configs.show_app_update_dialog = parse_bool(
                processed_settings.get(
                    AppSettingKeys.ANDROID_SHOW_APP_UPDATE_DIALOG, (False, False)
                )[1]
            )
            configs.show_trial_confirm_dialog = parse_bool(
                processed_settings.get(
                    AppSettingKeys.ANDROID_TRIAL_CONFIRM_DIALOG, (False, True)
                )[1]
            )
            configs.min_app_version = processed_settings.get(
                AppSettingKeys.ANDROID_MIN_APP_VERSION, (False, None)
            )[1]
            configs.app_update_url = processed_settings.get(
                AppSettingKeys.ANDROID_APP_UPDATE_URL, (False, None)
            )[1]
            
            if not configs.app_update_url or not configs.min_app_version:
                configs.show_app_update_dialog = False
            

            payment_carousel_index = processed_settings.get(
                AppSettingKeys.PAYMENT_CAROUSEL_INDEX, (False, None)
            )[1]
            configs.show_payment_carousel_index = (
                parse_int(payment_carousel_index) if payment_carousel_index else None
            )

            # Process support numbers, prioritizing external values
            if any(is_ext for is_ext, _ in processed_support_numbers):
                processed_support_numbers = [
                    val for is_ext, val in processed_support_numbers if is_ext
                ]
            else:
                processed_support_numbers = [
                    val for _, val in processed_support_numbers
                ]

            configs.support_numbers = [
                SupportNumber(
                    dialcode=support.dialcode,
                    phone_number=support.phone_number,
                    has_whatsapp=support.has_whatsapp,
                    enable_calling=support.enable_calling
                )
                for support in (
                    json_to_type(SupportNumberJsonModel, v)
                    for v in processed_support_numbers
                )
                if support
            ]

            # Process payment carousel image, prioritizing external values
            if any(is_ext for is_ext, _ in payment_carousel_images):
                payment_carousel_images = [
                    val for is_ext, val in payment_carousel_images if is_ext
                ]
            else:
                payment_carousel_images = [val for _, val in payment_carousel_images]

            configs.payment_carousel_images = (
                payment_carousel_images if payment_carousel_images else None
            )

            # Process home screen dialogs, prioritizing external values
            home_screen_dialogs = []
            if any(is_ext for is_ext, _ in home_screen_dialog_dict.values()):
                home_screen_dialogs = [
                    (key, val)
                    for key, (is_ext, val) in home_screen_dialog_dict.items()
                    if is_ext
                ]
            else:
                home_screen_dialogs = [
                    (key, val) for key, (_, val) in home_screen_dialog_dict.items()
                ]

            # Convert to DialogItem list using from_model and deserialization
            configs.home_screen_dialogs = (
                [
                    DialogItem.from_model(_id, dialog)
                    for _id, dialog in (
                        (key, json_to_type(DialogModel, value))
                        for key, value in home_screen_dialogs
                    )
                    if _id and dialog
                ]
                if home_screen_dialogs
                else None
            )

            # Process multi-value settings based on external_id filtering
            for group, values in processed_list_settings.items():
                if multi_value_groups[
                    group
                ]:  # If any external value exists, keep only external values
                    values = [val for is_ext, val in values if is_ext]
                else:  # Otherwise, keep all values
                    values = [val for _, val in values]

                # Assign values to their respective config attributes
                match group:
                    case AppSettingKeys.AppTabs._GROUP:
                        configs.tabs = [
                            AppBottomTab(
                                id=str(tab.id),
                                title=tab.title,
                                icon_url=tab.icon_url,
                                active_icon_url=tab.active_icon_url,
                                is_political=tab.is_political,
                                category_type_id=tab.category_type_id,
                            )
                            for tab in (
                                json_to_type(AppTabJsonModel, v) for v in values
                            )
                            if tab
                        ]
                    case AppSettingKeys.SocialLinks._GROUP:
                        configs.social_links = [
                            SocialLink(
                                title=link.title,
                                icon_url=link.icon_url,
                                site_url=link.site_url,
                            )
                            for link in (
                                json_to_type(SocialLinkJsonModel, v) for v in values
                            )
                            if link
                        ]

            pipeline = [
                {
                    "$match": {
                        Category.Fields.TYPE_ID: CategoryType.I.POSTER_CATEGORY,
                        Category.Fields.DELETED: False,
                        Category.Fields.IS_ACTIVE: True,
                    }
                },
                {
                    "$lookup": {
                        "from": CategoryExtendedAttribute.__collection__,
                        "localField": f"{Category.Fields.ID}",
                        "foreignField": f"{CategoryExtendedAttribute.Fields.ENTITY_ID}",
                        "pipeline": [
                            {
                                "$match": {
                                    CategoryExtendedAttribute.Fields.KEY: {
                                        "$in": [
                                            CategoryExtendedAttribute.K.PC.VISIBILITY_RULE,
                                            CategoryExtendedAttribute.K.PC.TITLE_HTML,
                                        ]
                                    },
                                    CategoryExtendedAttribute.Fields.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    CategoryExtendedAttribute.Fields.KEY: 1,
                                    CategoryExtendedAttribute.Fields.TEXT: 1,
                                    CategoryExtendedAttribute.Fields.JSON_VAL: 1,
                                }
                            },
                        ],
                        "as": "attributes",
                    }
                },
                {
                    "$project": {
                        Category.Fields.ID: 1,
                        Category.Fields.TITLE: 1,
                        Category.Fields.SORTING_ORDER: 1,
                        "attributes": 1,
                    }
                },
            ]

            cursor = self._category_repo.get_async_collection().aggregate(pipeline)
            greeting_categories: List[_AppTabCategory] = []

            for record in await cursor.to_list(length=None):
                category = _AppTabCategory(
                    id=record[Category.Fields.ID],
                    title=record.get(Category.Fields.TITLE, ""),
                    order=record.get(Category.Fields.SORTING_ORDER, 0),
                )

                visibility_rules: List[PosterCategoryVisibilityRuleModel] = []
                for it in record.get("attributes", []):
                    attr_key = it.get(CategoryExtendedAttribute.Fields.KEY)

                    match attr_key:
                        case CategoryExtendedAttribute.K.PC.VISIBILITY_RULE:
                            visibility_rules.append(
                                json_to_type(
                                    PosterCategoryVisibilityRuleModel,
                                    it.get(CategoryExtendedAttribute.Fields.JSON_VAL),
                                )
                            )

                        case CategoryExtendedAttribute.K.PC.TITLE_HTML:
                            category.title_html = it.get(
                                CategoryExtendedAttribute.Fields.TEXT
                            )

                is_visible = True
                for rule in visibility_rules:
                    match rule.type_id:
                        case PosterCategoryVisibilityRuleType.DAY_OF_WEEK:
                            if isinstance(rule.value, str):
                                valid_days = {
                                    day.strip() for day in rule.value.split(",")
                                }
                                if current_weekday not in valid_days:
                                    is_visible = False

                        case PosterCategoryVisibilityRuleType.BEFORE_DATE:
                            if (
                                isinstance(rule.value, datetime)
                                and rule.value.tzinfo is not None
                            ):
                                if dtnow >= rule.value:
                                    is_visible = False

                        case PosterCategoryVisibilityRuleType.AFTER_DATE:
                            if (
                                isinstance(rule.value, datetime)
                                and rule.value.tzinfo is not None
                            ):
                                if dtnow <= rule.value:
                                    is_visible = False

                if not is_visible:
                    continue
                greeting_categories.append(category)

            greeting_categories.sort(
                key=lambda x: x.order if x.order != 0 else float("inf")
            )

            cursor = self._poster_template_repo.get_async_collection().find(
                {
                    PosterTemplate.Fields.IS_ACTIVE: True,
                    PosterTemplate.Fields.DELETED: False,
                },
                {PosterTemplate.Fields.ID: 1, PosterTemplate.Fields.TYPE_ID: 1},
            )

            political_template_ids, greeting_template_ids = set(), set()
            for it in await cursor.to_list(length=None):
                template_id = it.get(PosterTemplate.Fields.ID)
                match parse_enum(
                    PosterTemplateType,
                    it.get(PosterTemplate.Fields.TYPE_ID),
                    PosterTemplateType.GREETING,
                ):
                    case PosterTemplateType.GREETING:
                        greeting_template_ids.add(template_id)
                    case PosterTemplateType.POLITICAL:
                        political_template_ids.add(template_id)

            configs.political_template_ids = list(political_template_ids)
            configs.greeting_template_ids = list(greeting_template_ids)

            for tab in [t for t in configs.tabs if not t.is_political]:
                tab.poster_categories.extend(
                    [
                        AppBottomTabCategory(
                            id=tc.id, title=tc.title, title_html=tc.title_html
                        )
                        for tc in greeting_categories
                    ]
                )

            await self._cache_store.set_async(cache_key, configs)
            return GenericResult(succeeded=True, data=configs)

        except Exception as e:
            return GenericResult(
                succeeded=False, messages=[f"Failed to get configurations data: {e}"]
            )
