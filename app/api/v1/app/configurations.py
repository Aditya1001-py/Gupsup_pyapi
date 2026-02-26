from typing import Dict, List, Optional
from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.cache import ICacheStore
from ....core.base import BaseQueryHandler
from ....core.utils import parse_bool
from ....core.config import ZegoCloudConfig
from ....schemas.queries import BaseQuery, CacheableModel
from ....schemas.context import RequestContext
from ....schemas.responses import BaseResponse
from ....schemas.enums import Platform
from ....data.repository import Repository
from ....data.models.setting import Setting
from ....data.models.preference import Preference, SupportNumber, SocialLink


_LOGGER = getLogger(__name__)

class ConfigurationQuery(BaseQuery, CacheableModel):
    """
    Represent the configuration query with caching filter.
    """

    __cache_key__ = f"App{__qualname__}:{{0}}"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60


class SupportNumberModel(BaseResponse):
    """Model representing support contact number details."""

    dialcode: str = Field(
        ..., description="Dial code for the support number (e.g., '+1')."
    )
    phone_number: str = Field(
        ..., description="Support phone number without dial code."
    )
    whatsapp_enabled: bool = Field(
        default=False,
        description="Indicates if WhatsApp support is available on this number.",
    )
    calling_enabled: bool = Field(
        default=False,
        description="Indicates if calling support is available on this number.",
    )


class SocialLinkModel(BaseResponse):
    """Represents a social media link with an associated icon."""

    title: str = Field(..., description="Name of social link.")
    icon_asset_url: str = Field(
        ..., description="The URL of the icon representing the social media link."
    )
    target_url: str = Field(..., description="The URL to the social media site.")


class PremiumPurchaseOptionModel(BaseResponse):
    """Model representing premium purchase option details."""

    product_id: Optional[str] = Field(
        default=None, description="Unique identifier for the premium product."
    )
    trial_confirm_dialog_enabled: bool = Field(
        default=False,
        description="Indicates if trial confirmation dialog should be shown.",
    )


class AppUpdateDialogOptionModel(BaseResponse):
    """Model representing app update dialog options."""

    text: Optional[str] = Field(
        default=None, description="Text to display in the app update dialog."
    )
    update_url: Optional[str] = Field(
        default=None, description="URL to prompt users for app updates."
    )
    minimum_version: Optional[str] = Field(
        default=None, description="Minimum required app version for access."
    )


class ConfigurationResponse(BaseResponse):
    """Configuration for the authentication screen, including visual and integration settings."""

    term_condition_url: Optional[str] = Field(
        default=None, description="URL for 'Terms and Conditions'."
    )
    privacy_policy_url: Optional[str] = Field(
        default=None, description="URL for 'Privacy Policy'."
    )
    refund_policy_url: Optional[str] = Field(
        default=None, description="URL for 'Refund Policy'."
    )
    about_us_url: Optional[str] = Field(
        default=None, description="URL for 'About Us' page."
    )
    support_numbers: List[SupportNumberModel] = Field(
        default_factory=list, description="List of support contact numbers."
    )
    premium_purchase_enabled: bool = Field(
        default=False, description="Indicates if premium purchase options are enabled."
    )
    premium_purchase_options: Optional[PremiumPurchaseOptionModel] = Field(
        default=None, description="Details of premium purchase options."
    )
    app_update_dialog_enabled: bool = Field(
        default=False, description="Indicates if app update dialog should be shown."
    )
    app_update_dialog_options: Optional[AppUpdateDialogOptionModel] = Field(
        default=None, description="Options for the app update dialog."
    )
    app_share_text: Optional[str] = Field(
        default=None, description="Default text used when sharing the app."
    )
    app_share_image_url: Optional[str] = Field(
        default=None, description="URL of the image used when sharing the app."
    )
    social_links: List[SocialLinkModel] = Field(
        default_factory=list, description="List of social media links."
    )
    zego_app_id: Optional[str] = Field(
        default=None, description="Zego Cloud Application ID."
    )


class ConfigurationQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        cache_store: ICacheStore,
        zego_config: ZegoCloudConfig,
        setting_repo: Repository[Setting],
        preference_repo: Repository[Preference],
    ) -> None:
        self._cache_store = cache_store
        self._zego_config = zego_config
        self._request_ctx = request_ctx
        self._setting_repo = setting_repo
        self._preference_repo = preference_repo

    async def handle(self, query: ConfigurationQuery) -> ConfigurationResponse:
        _LOGGER.info("Handling configuration query: %s", query)
        try:
            query.add_cache_args(self._request_ctx.platform.name.lower())
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if configs := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for configuration query: %s", cache_key)
                    return configs

            settings = await self._setting_repo.find_async(
                {
                    Setting.F.DELETED: False,
                    Setting.F.IS_ACTIVE: True,
                    "$or": [
                        {
                            Setting.F.KEY: {
                                "$in": [
                                    Setting.Keys.PRIVACY_POLICY_URL,
                                    Setting.Keys.TERMS_CONDITIONS_URL,
                                    Setting.Keys.REFUND_POLICY_URL,
                                    Setting.Keys.ABOUT_US_URL,
                                    Setting.Keys.APP_SHARE_TEXT,
                                    Setting.Keys.APP_SHARE_IMAGE_URL,
                                ]
                            }
                        },
                        {
                            Setting.F.GROUP: {
                                "$in": [
                                    Setting.Keys.PrimiumPurchase._GROUP,
                                    Setting.Keys.AppUpdateDialog._GROUP,
                                ]
                            }
                        },
                    ],
                }
            )

            valid_groups = {
                Setting.Keys.PrimiumPurchase._GROUP,
                Setting.Keys.AppUpdateDialog._GROUP,
            }
            group_configs: Dict[str, List[Setting]] = {}
            configs = ConfigurationResponse(zego_app_id=self._zego_config.app_id)
            for it in settings:
                if it.group in valid_groups:
                    group_configs.setdefault(it.group, []).append(it)
                    continue

                if it.key == Setting.Keys.TERMS_CONDITIONS_URL:
                    configs.term_condition_url = it.value
                elif it.key == Setting.Keys.PRIVACY_POLICY_URL:
                    configs.privacy_policy_url = it.value
                elif it.key == Setting.Keys.REFUND_POLICY_URL:
                    configs.refund_policy_url = it.value
                elif it.key == Setting.Keys.ABOUT_US_URL:
                    configs.about_us_url = it.value
                elif it.key == Setting.Keys.APP_SHARE_TEXT:
                    configs.app_share_text = it.value
                elif it.key == Setting.Keys.APP_SHARE_IMAGE_URL:
                    configs.app_share_image_url = it.value

            if pp_configs := group_configs.get(Setting.Keys.PrimiumPurchase._GROUP):
                _LOGGER.debug("Processing Premium Purchase configurations")
                pp_enable_config = next(
                    (
                        c
                        for c in pp_configs
                        if c.key == Setting.Keys.PrimiumPurchase.ENABLED
                    ),
                    None,
                )

                if pp_enable_config and parse_bool(pp_enable_config.value):
                    pp_options = PremiumPurchaseOptionModel()
                    for it in pp_configs:
                        if it.key == Setting.Keys.PrimiumPurchase.PRODUCT_ID:
                            pp_options.product_id = it.value
                        elif (
                            it.key
                            == Setting.Keys.PrimiumPurchase.TRAIL_CONFIRM_DIALOG_ENABLED
                        ):
                            pp_options.trial_confirm_dialog_enabled = parse_bool(
                                it.value
                            )

                    if not pp_options.product_id:
                        _LOGGER.warning(
                            "Premium Purchase enabled but Product ID is missing."
                        )
                        pp_options = None

                    configs.premium_purchase_enabled = pp_options is not None
                    configs.premium_purchase_options = pp_options

            if au_configs := group_configs.get(Setting.Keys.AppUpdateDialog._GROUP):
                _LOGGER.debug("Processing App Update Dialog configurations")
                au_enable_config = next(
                    (
                        c
                        for c in au_configs
                        if c.key == Setting.Keys.AppUpdateDialog.ENABLED
                    ),
                    None,
                )

                if au_enable_config and parse_bool(au_enable_config.value):
                    au_options = AppUpdateDialogOptionModel()
                    for it in au_configs:
                        if it.key == Setting.Keys.AppUpdateDialog.MESSAGE_TEXT:
                            au_options.text = it.value
                        elif it.key == Setting.Keys.AppUpdateDialog.UPDATE_URL:
                            au_options.update_url = it.value
                        elif it.key == Setting.Keys.AppUpdateDialog.MINIMUM_VERSION:
                            au_options.minimum_version = it.value

                    configs.app_update_dialog_enabled = True
                    configs.app_update_dialog_options = au_options

            prefrence_keys = [SupportNumber.KEY, SocialLink.KEY]
            prefrences = await self._preference_repo.find_async(
                {
                    Preference.F.DELETED: False,
                    Preference.F.IS_ACTIVE: True,
                    Preference.F.PLATFORM_ID: {
                        "$in": [
                            Platform.COMMON.value,
                            self._request_ctx.platform.value,
                        ]
                    },
                    Preference.F.KEY: {"$in": prefrence_keys},
                }
            )

            # Group preferences by key + platform (multiple allowed)
            preference_map: Dict[str, Dict[Platform, List[Preference]]] = {}
            for it in prefrences:
                if it.key not in preference_map:
                    preference_map[it.key] = {}

                if it.platform not in preference_map[it.key]:
                    preference_map[it.key][it.platform] = []

                preference_map[it.key][it.platform].append(it)

            # Resolve per-key with priority
            for key in prefrence_keys:
                if key not in preference_map:
                    continue

                # Priority 1: platform-specific list
                prefs_list = None
                if self._request_ctx.platform in preference_map[key]:
                    prefs_list = preference_map[key][self._request_ctx.platform]

                # Priority 2: COMMON list
                elif Platform.COMMON in preference_map[key]:
                    prefs_list = preference_map[key][Platform.COMMON]

                if not prefs_list:
                    continue

                for pref in prefs_list:
                    if not isinstance(pref.value, dict):
                        continue

                    try:
                        if key == SupportNumber.KEY:
                            sn = SupportNumber.model_validate(pref.value, by_alias=True)
                            configs.support_numbers.append(
                                SupportNumberModel(
                                    dialcode=sn.dialcode,
                                    phone_number=sn.phone_number,
                                    whatsapp_enabled=sn.whatsapp_enabled,
                                    calling_enabled=sn.calling_enabled,
                                )
                            )

                        elif key == SocialLink.KEY:
                            sl = SocialLink.model_validate(pref.value, by_alias=True)
                            configs.social_links.append(
                                SocialLinkModel(
                                    title=sl.title,
                                    icon_asset_url=sl.icon_asset_url,
                                    target_url=sl.target_url,
                                )
                            )

                    except Exception as ex:
                        _LOGGER.exception(
                            "Error parsing preference Key:%s | Id:%s | Exc:%s",
                            key,
                            pref.id,
                            ex,
                        )

            await self._cache_store.set_async(cache_key, configs)
            _LOGGER.info("Configuration query handled successfully")

            return configs

        except Exception as e:
            _LOGGER.exception("Error handling configuration query: %s", e)
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An unexpected error occurred while processing the request.",
                    str(e),
                ],
            )
