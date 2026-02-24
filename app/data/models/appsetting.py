from enum import Enum
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from dataclasses_json import LetterCase, dataclass_json
from pydantic import Field
from datetime import datetime, timezone
from ...schemas.enums import Environment
from ...core.utils import enum_dataclass_json_config
from .base import SoftDeletedEntity
from ...core.base import UniqueId


class AppSetting(SoftDeletedEntity):
    """Model representing an application configuration setting."""

    __collection__ = "appsettings"

    setting_key: UniqueId = Field(..., description="Key identifying the configuration")
    setting_group: Optional[str] = Field(
        default=None, description="Group to which the configuration belongs"
    )
    setting_value: str = Field(..., description="Value of the configuration")
    environment_type_id: Optional[int] = Field(
        default=None, description="Environment type identifier"
    )
    is_read_only: bool = Field(
        default=False, description="Indicates if the configuration is read-only"
    )
    external_id: Optional[str] = Field(
        default=None, description="External ID, if applicable"
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the configuration was created",
    )
    created_by: str = Field(
        ...,
        min_length=24,
        max_length=24,
        description="User who created the configuration",
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the configuration was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User who last modified the configuration key"
    )
    is_active: bool = Field(
        default=True, description="Indicates if the configuration is active"
    )

    @property
    def environment_type(self) -> Environment:
        return Environment(self.type_id)

    @environment_type.setter
    def environment_type(self, type: Environment):
        self.type_id = type.value

    class Fields(SoftDeletedEntity.Fields):
        SETTING_KEY = "SettingKey"
        SETTING_GROUP = "SettingGroup"
        SETTING_VALUE = "SettingValue"
        ENVIRONMENT_TYPE_ID = "EnvironmentTypeId"
        IS_READ_ONLY = "IsReadOnly"
        EXTERNAL_ID = "ExternalId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class AppSettingKeys:
    SUPPORT_NUMBER = "SupportNumber"
    ABOUT_US_URL = "AboutUsLink"
    COPYRIGHT_TEXT = "CopyrightText"
    TERMS_CONDITIONS_URL = "TermsConditionsLink"
    PRIVACY_POLICY_URL = "PrivacyPolicyLink"
    REFUND_POLICY_URL = "RefundPolicyUrl"
    SHARE_APP_TEXT = "ShareAppText"
    SHARE_APP_IMAGE = "ShareAppImage"
    DEFAULT_GREETINGS_TEMPLATE = "DefaultGreetingTemplate"
    ANDROID_GREETING_TAB_CATEGORY_COUNT_LIMIT = "AndroidGreetingTabCategoryCountLimit"
    ANDROID_GREETING_TAB_CATEGORY_LINE_LIMIT = "AndroidGreetingTabCategoryLineLimit"
    ANDROID_PREMIUM_ACTIVE = "AndroidPremiumActive"
    ANDROID_PREMIUM_PRODUCT_ID = "AndroidPremiumProductId"
    ANDROID_ADMOB_ACTIVE = "AndroidAdmobActive"
    ANDROID_MIN_APP_VERSION = "AndroidMinAppVersion"
    ANDROID_APP_UPDATE_URL = "AndroidAppUpdateUrl"
    ANDROID_SHOW_APP_UPDATE_DIALOG = "AndroidShowAppUpdateDialog" 
    SHOW_PAYMENT_CAROUSEL = "ShowPaymentCarousel"
    PAYMENT_CAROUSEL_INDEX = "PaymentCarouselIndex"
    PAYMENT_CAROUSEL_IMAGE = "PaymentCarouselImage"
    ANDROID_HOME_DIALOG = "AndroidHomeDialog"
    ANDROID_TRIAL_CONFIRM_DIALOG = "AndroidTrialConfirmDialog"

    class SocialLinks:
        _GROUP = "SocialLinks"
        FACEBOOK = "Facebook"
        WHATSAPP_CHANNEL = "WhatsAppChannel"
        YOUTUBE = "YouTube"
        INSTAGRAM = "Instagram"

    class AppTabs:
        _GROUP = "AppTabs"
        POLITICAL = "Poltical"
        GREETING = "Greeting"

    class OAuth:
        _GROUP = "OAuth"
        TITLE_TEXT = "TitleText"
        DESCRIPTION_TEXT = "DescriptionText"
        BACKGROUND_IMAGE_URL = "BackgroundImageUrl"

    class GoogleOAuth:
        _GROUP = "GoogleOAuth"
        WEB_CLIENT_ID = "WebClientId"
        ANDROID_CLIENT_ID = "AndroidClientId"
        REQUEST_SCOPE = "RequestScope"


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class AppTabJsonModel:
    id: int
    title: str
    icon_url: str
    active_icon_url: Optional[str] = None
    is_political: bool = False
    category_type_id: Optional[str] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class SupportNumberJsonModel:
    phone_number: str
    dialcode: str = "+91"
    has_whatsapp: bool = False
    enable_calling: bool = False


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class SocialLinkJsonModel:
    title: str
    icon_url: str
    site_url: str


class DialogType(Enum):
    """Defines the type of dialog content to display."""

    WEB = 100  # Represents a dialog that displays a web page
    IMAGE = 200  # Represents a dialog that displays an image


class DialogTargetType(Enum):
    """Defines the target action when a dialog element is interacted with."""

    NONE = 0  # No action is triggered
    WEB = 100  # Navigates to a web page
    SCREEN = 200  # Navigates to an internal screen or route


class DialogIntervalType(Enum):
    """Defines how often the dialog should be displayed to the user."""

    NONE = 0  # No repetition; show only once or controlled manually
    DAY = 100  # Show the dialog once per day
    HOUR = 200  # Show the dialog once per hour


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class DialogWebPageConfigModel:
    """Configuration for a web page shown in a dialog."""

    page_url: str
    callback_url: str
    format_url: bool = False
    format_keys: Optional[List[str]] = None
    callback_target_type: DialogTargetType = field(
        default=DialogTargetType.NONE,
        metadata=enum_dataclass_json_config(DialogTargetType),
    )
    callback_target_value: Optional[str] = None
    callback_target_args: Optional[Dict[str, Any]] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class DialogImageConfigModel:
    """Configuration for an image shown in a dialog."""

    image_url: str
    target_type: DialogTargetType = field(
        default=DialogTargetType.NONE,
        metadata=enum_dataclass_json_config(DialogTargetType),
    )
    target_value: Optional[str] = None
    target_args: Optional[Dict[str, Any]] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class DialogScreenConfigModel:
    """Screen layout and animation configuration for the dialog."""

    fill_max: bool = True
    width: Optional[int] = None
    height: Optional[int] = None
    top_offset: Optional[int] = None
    left_offset: Optional[int] = None
    padding_left: Optional[float] = None
    padding_top: Optional[float] = None
    padding_right: Optional[float] = None
    padding_bottom: Optional[float] = None
    corner_radius_top_start: Optional[float] = None
    corner_radius_top_end: Optional[float] = None
    corner_radius_bottom_start: Optional[float] = None
    corner_radius_bottom_end: Optional[float] = None
    animate_on_show: bool = False
    on_show_animation_duration: Optional[int] = None
    animate_on_close: bool = False
    on_close_animation_duration: Optional[int] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class DialogModel:
    """Complete definition of a dialog item."""

    type: DialogType = field(
        default=DialogType.IMAGE,
        metadata=enum_dataclass_json_config(DialogType),
    )
    web_page_config: Optional[DialogWebPageConfigModel] = None
    image_config: Optional[DialogImageConfigModel] = None
    screen_config: DialogScreenConfigModel = field(
        default_factory=DialogScreenConfigModel
    )
    interval_type: Optional[DialogIntervalType] = field(
        default=None,
        metadata=enum_dataclass_json_config(DialogIntervalType),
    )
    interval_value: Optional[int] = None
    max_show_count: Optional[int] = None
    is_dismissible: bool = True
