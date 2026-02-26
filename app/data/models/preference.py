from enum import Enum
from typing import Any, ClassVar, Dict, List, Optional
from pydantic import Field
from .base import SoftDeletedEntity, EntityBaseModel, AuditableEntity
from ...schemas.enums import Platform, Gender


class Preference(SoftDeletedEntity, AuditableEntity):
    """Model representing application preferences and configuration settings for different platforms."""

    __collection__ = "preferences"

    key: str = Field(
        ...,
        description="Unique identifier for the preference (e.g., 'dialog_defaults', 'slider_limits').",
    )
    group: Optional[str] = Field(
        default=None,
        description="Logical grouping for related preferences (e.g., 'ui_settings', 'api_config').",
    )
    value: Any = Field(
        default=None,
        description="Preference value of any type - handled based on key context.",
    )
    platform_id: int = Field(
        default=Platform.COMMON.value,
        description="Numeric identifier for the target platform (Android, iOS, Web, etc.).",
    )
    description: Optional[str] = Field(
        default=None,
        description="Optional description of what this preference controls.",
    )
    is_active: bool = Field(
        default=True, description="Whether the preference is active or overridden."
    )

    @property
    def platform(self) -> Platform:
        """Get the platform enum corresponding to platform_id."""
        return Platform(self.platform_id)

    @platform.setter
    def platform(self, value: Platform):
        """Set the platform ID based on a Platform enum value."""
        self.platform_id = value.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Preference model."""
        
        KEY = "Key"
        GROUP = "Group"
        VALUE = "Value"
        PLATFORM_ID = "PlatformId"
        DESCRIPTION = "Description"
        IS_ACTIVE = "IsActive"

    class Keys:
        """Predefined preference keys for common settings."""

        pass


class OAuthPrefrence(EntityBaseModel):
    KEY: ClassVar[str] = "OAuth"

    title: Optional[str] = Field(
        default=None, description="Main heading of the authentication screen."
    )
    background_image_url: Optional[str] = Field(
        default=None,
        description="URL of the background image for the authentication screen.",
    )
    offer_text: Optional[str] = Field(
        default=None, description="Text describing the special offer for new users."
    )
    offer_talk_time: Optional[int] = Field(
        default=None, description="Amount of talk time (in minutes) to offer new users."
    )
    offer_marked_price: Optional[float] = Field(
        default=None, description="Marked price of the offer for new users."
    )
    offer_price: Optional[float] = Field(
        default=None, description="Discounted price of the offer for new users."
    )


class SupportNumber(EntityBaseModel):
    """Model representing a support contact number."""

    KEY: ClassVar[str] = "SupportNumber"

    dialcode: str = Field(
        default="+91", description="The dialing code for the country."
    )
    phone_number: str = Field(..., description="The actual phone number for support.")
    whatsapp_enabled: bool = Field(
        default=True,
        description="Flag indicating whether WhatsApp support is enabled.",
    )
    calling_enabled: bool = Field(
        default=False, description="Flag indicating whether calling support is enabled."
    )


class SocialLink(EntityBaseModel):
    """Model representing a social media link with an associated icon."""

    KEY: ClassVar[str] = "SocialLink"

    title: str = Field(..., description="Name of social link.")
    icon_asset_url: str = Field(
        ..., description="The URL of the icon representing the social media link."
    )
    target_url: str = Field(..., description="The URL to the social media site.")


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


class DialogWebPageConfig(EntityBaseModel):
    """Configuration for a web page shown in a dialog."""

    page_url: str = Field(..., description="URL of the web page to display in dialog.")
    callback_url: str = Field(
        ..., description="URL to callback after page interaction."
    )
    format_url: bool = Field(
        default=False, description="Whether to format the URL with parameters."
    )
    format_keys: Optional[List[str]] = Field(
        default=None, description="Keys to use for URL formatting."
    )
    callback_target_type: DialogTargetType = Field(
        default=DialogTargetType.NONE,
        description="Type of action to perform on callback.",
    )
    callback_target_value: Optional[str] = Field(
        default=None, description="Target value for the callback action."
    )
    callback_target_args: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional arguments for callback action."
    )

    class F:
        """Database field names for DialogWebPageConfig."""

        PAGE_URL = "PageUrl"
        CALLBACK_URL = "CallbackUrl"
        FORMAT_URL = "FormatUrl"
        FORMAT_KEYS = "FormatKeys"
        CALLBACK_TARGET_TYPE = "CallbackTargetType"
        CALLBACK_TARGET_VALUE = "CallbackTargetValue"
        CALLBACK_TARGET_ARGS = "CallbackTargetArgs"


class DialogImageConfig(EntityBaseModel):
    """Configuration for an image shown in a dialog."""

    image_url: str = Field(..., description="URL of the image to display in dialog.")
    target_type: DialogTargetType = Field(
        default=DialogTargetType.NONE,
        description="Type of action to perform when image is clicked.",
    )
    target_value: Optional[str] = Field(
        default=None, description="Target value for the click action."
    )
    target_args: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional arguments for click action."
    )

    class F:
        """Database field names for DialogImageConfig."""

        IMAGE_URL = "ImageUrl"
        TARGET_TYPE = "TargetType"
        TARGET_VALUE = "TargetValue"
        TARGET_ARGS = "TargetArgs"


class DialogScreenConfig(EntityBaseModel):
    """Screen layout and animation configuration for the dialog."""

    fill_max: bool = Field(
        default=True, description="Whether dialog fills maximum available space."
    )
    width: Optional[int] = Field(default=None, description="Fixed width in pixels.")
    height: Optional[int] = Field(default=None, description="Fixed height in pixels.")
    top_offset: Optional[int] = Field(
        default=None, description="Top margin offset in pixels."
    )
    left_offset: Optional[int] = Field(
        default=None, description="Left margin offset in pixels."
    )
    padding_left: Optional[float] = Field(
        default=None, description="Left padding in density-independent pixels."
    )
    padding_top: Optional[float] = Field(
        default=None, description="Top padding in density-independent pixels."
    )
    padding_right: Optional[float] = Field(
        default=None, description="Right padding in density-independent pixels."
    )
    padding_bottom: Optional[float] = Field(
        default=None, description="Bottom padding in density-independent pixels."
    )
    corner_radius_top_start: Optional[float] = Field(
        default=None, description="Top-start corner radius."
    )
    corner_radius_top_end: Optional[float] = Field(
        default=None, description="Top-end corner radius."
    )
    corner_radius_bottom_start: Optional[float] = Field(
        default=None, description="Bottom-start corner radius."
    )
    corner_radius_bottom_end: Optional[float] = Field(
        default=None, description="Bottom-end corner radius."
    )
    animate_on_show: bool = Field(
        default=False, description="Whether to animate when showing dialog."
    )
    on_show_animation_duration: Optional[int] = Field(
        default=None, description="Show animation duration in milliseconds."
    )
    animate_on_close: bool = Field(
        default=False, description="Whether to animate when closing dialog."
    )
    on_close_animation_duration: Optional[int] = Field(
        default=None, description="Close animation duration in milliseconds."
    )

    class F:
        """Database field names for DialogScreenConfig."""

        FILL_MAX = "FillMax"
        WIDTH = "Width"
        HEIGHT = "Height"
        TOP_OFFSET = "TopOffset"
        LEFT_OFFSET = "LeftOffset"
        PADDING_LEFT = "PaddingLeft"
        PADDING_TOP = "PaddingTop"
        PADDING_RIGHT = "PaddingRight"
        PADDING_BOTTOM = "PaddingBottom"
        CORNER_RADIUS_TOP_START = "CornerRadiusTopStart"
        CORNER_RADIUS_TOP_END = "CornerRadiusTopEnd"
        CORNER_RADIUS_BOTTOM_START = "CornerRadiusBottomStart"
        CORNER_RADIUS_BOTTOM_END = "CornerRadiusBottomEnd"
        ANIMATE_ON_SHOW = "AnimateOnShow"
        ON_SHOW_ANIMATION_DURATION = "OnShowAnimationDuration"
        ANIMATE_ON_CLOSE = "AnimateOnClose"
        ON_CLOSE_ANIMATION_DURATION = "OnCloseAnimationDuration"


class Dialog(EntityBaseModel):
    """Complete definition of a dialog item."""

    KEY: ClassVar[str] = "Dialog"

    type: DialogType = Field(
        default=DialogType.IMAGE,
        description="Type of dialog content to display (web page or image).",
    )
    web_page_config: Optional[DialogWebPageConfig] = Field(
        default=None, description="Configuration for web page dialogs."
    )
    image_config: Optional[DialogImageConfig] = Field(
        default=None, description="Configuration for image dialogs."
    )
    screen_config: DialogScreenConfig = Field(
        default_factory=DialogScreenConfig,
        description="Screen layout and animation configuration.",
    )
    interval_type: Optional[DialogIntervalType] = Field(
        default=None,
        description="How often the dialog should be displayed.",
    )
    interval_value: Optional[int] = Field(
        default=None, description="Interval value for display frequency."
    )
    max_show_count: Optional[int] = Field(
        default=None, description="Maximum number of times to show dialog."
    )
    is_dismissible: bool = Field(
        default=True, description="Whether user can dismiss the dialog."
    )

    class F:
        """Database field names for Dialog."""

        TYPE = "Type"
        WEB_PAGE_CONFIG = "WebPageConfig"
        IMAGE_CONFIG = "ImageConfig"
        SCREEN_CONFIG = "ScreenConfig"
        INTERVAL_TYPE = "IntervalType"
        INTERVAL_VALUE = "IntervalValue"
        MAX_SHOW_COUNT = "MaxShowCount"
        IS_DISMISSIBLE = "IsDismissible"


class Avatar(EntityBaseModel):
    """Model representing an avatar option."""

    KEY: ClassVar[str] = "Avatar"

    url: str = Field(..., description="URL of the avatar image.")
    gender_id: int = Field(..., description="Numeric identifier for the avatar gender.")
    is_active: bool = Field(
        default=True, description="Whether the avatar is active and selectable."
    )

    @property
    def gender(self) -> Gender:
        """Get the gender enum corresponding to gender_id."""
        return Gender(self.gender_id)

    @gender.setter
    def gender(self, value: Gender):
        """Set the gender ID based on   a Gender enum value."""
        self.gender_id = value.value

    class F:
        """Database field names for Avatar."""

        URL = "Url"
        GENDER_ID = "GenderId"
        IS_ACTIVE = "IsActive"
