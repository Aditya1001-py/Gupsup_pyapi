from pydantic import Field
from typing import Any, Dict, Optional, List, Union

from ....core.base import UniqueId
from ....schemas.responses import BaseResponse
from ....data.models.appsetting import (
    DialogIntervalType,
    DialogTargetType,
    DialogType,
    DialogImageConfigModel,
    DialogScreenConfigModel,
    DialogModel,
    DialogWebPageConfigModel,
)


class AppBottomTabCategory(BaseResponse):
    """
    Represents a category in the app's bottom tab for navigation.
    """

    id: UniqueId = Field(..., description="Unique identifier for the category")
    title: str = Field(..., description="Title of the category")
    title_html: Optional[str] = Field(
        default=None, description="The HTML-formatted title content of the category."
    )


class AppBottomTab(BaseResponse):
    """
    Represents the bottom tab configuration for the app, typically for navigation.
    """

    id: UniqueId = Field(..., description="The unique identifier for the bottom tab.")
    title: str = Field(..., description="The title of the bottom tab.")
    icon_url: str = Field(
        ..., description="The URL of the icon to be displayed for the tab."
    )
    active_icon_url: Optional[str] = Field(
        default=None,
        description="The URL of the active icon to be displayed when the tab is active.",
    )
    is_political: bool = Field(
        default=False, description="Indicates if the tab is political"
    )
    poster_categories: List[AppBottomTabCategory] = Field(
        default_factory=list,
        description="List of poster categories associated with the bottom tab.",
        deprecated=True,
    )
    category_type_id: Optional[str] = Field(
        default=None,
        description="Unique identifier for the type of category this item belongs to.",
    )


class SupportNumber(BaseResponse):
    """
    Represents a support phone number with associated details.
    """

    dialcode: str = Field(
        default="+91", description="The dialing code for the country."
    )
    phone_number: str = Field(..., description="The actual phone number for support.")
    has_whatsapp: bool = Field(
        default=False,
        description="Flag indicating if the support number is on WhatsApp.",
    )
    enable_calling: bool = Field(
        default=False, description="Flag indicating whether calling support is enabled."
    )


class SocialLink(BaseResponse):
    """Represents a social media link with an associated icon."""

    title: str = Field(..., description="Name of social link.")
    icon_url: str = Field(
        ..., description="The URL of the icon representing the social media link."
    )
    site_url: str = Field(..., description="The URL to the social media site.")


class DialogWebPageConfig(BaseResponse):
    """
    Configuration model for a web page action within a dialog.
    """

    page_url: str = Field(..., description="URL of the web page to open")
    format_url: bool = Field(
        False, description="Whether to interpolate dynamic keys in the page_url"
    )
    format_keys: Optional[List[str]] = Field(
        default=None,
        description="List of keys to replace in the page_url if format_url is true",
    )
    callback_url: str = Field(..., description="URL to call after action is completed")
    callback_target_type: DialogTargetType = Field(
        default=DialogTargetType.NONE,
        description="Type of the target after callback (WEB or SCREEN)",
    )
    callback_target_value: Optional[str] = Field(
        default=None,
        description="The value used by the callback target (e.g., screen ID or URL)",
    )
    callback_target_args: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Arguments to pass to the callback target",
    )

    @staticmethod
    def from_model(
        model: Optional[DialogWebPageConfigModel] = None,
    ) -> Optional["DialogWebPageConfig"]:
        if model is None:
            return None

        return DialogWebPageConfig(
            page_url=model.page_url,
            format_url=model.format_url,
            format_keys=model.format_keys,
            callback_url=model.callback_url,
            callback_target_type=model.callback_target_type,
            callback_target_value=model.callback_target_value,
            callback_target_args=model.callback_target_args,
        )


class DialogImageConfig(BaseResponse):
    """
    Configuration model for an image-based dialog.
    """

    image_url: str = Field(..., description="URL of the image to display")
    target_type: DialogTargetType = Field(
        default=DialogTargetType.NONE,
        description="Action type on image click (WEB or SCREEN)",
    )
    target_value: Optional[str] = Field(
        default=None,
        description="Target identifier (screen name or URL)",
    )
    target_args: Optional[Dict[str, str]] = Field(
        default=None,
        description="Arguments to pass to the target",
    )

    @staticmethod
    def from_model(
        model: Optional[DialogImageConfigModel] = None,
    ) -> Optional["DialogImageConfig"]:
        if model is None:
            return None

        return DialogImageConfig(
            image_url=model.image_url,
            target_type=model.target_type,
            target_value=model.target_value,
            target_args=model.target_args,
        )


class DialogScreenConfig(BaseResponse):
    """
    Configuration for positioning and animating a dialog on the screen.
    """

    fill_max: bool = Field(
        default=True,
        description="Whether the dialog should occupy the maximum available screen space",
    )
    width: Optional[int] = Field(
        default=None,
        description="Fixed width of the dialog in pixels (ignored if fill_max is True)",
    )
    height: Optional[int] = Field(
        default=None,
        description="Fixed height of the dialog in pixels (ignored if fill_max is True)",
    )
    top_offset: Optional[int] = Field(
        default=None,
        description="Distance in pixels from the top of the screen to position the dialog",
    )
    left_offset: Optional[int] = Field(
        default=None,
        description="Distance in pixels from the left of the screen to position the dialog",
    )
    padding_left: Optional[float] = Field(
        default=None, description="Padding from the left edge of the screen in pixels"
    )
    padding_top: Optional[float] = Field(
        default=None, description="Padding from the top edge of the screen in pixels"
    )
    padding_right: Optional[float] = Field(
        default=None, description="Padding from the right edge of the screen in pixels"
    )
    padding_bottom: Optional[float] = Field(
        default=None, description="Padding from the bottom edge of the screen in pixels"
    )
    corner_radius_top_start: Optional[float] = Field(
        default=None,
        description="Top-start corner radius of the dialog screen in pixels",
    )
    corner_radius_top_end: Optional[float] = Field(
        default=None, description="Top-end corner radius of the dialog screen in pixels"
    )
    corner_radius_bottom_start: Optional[float] = Field(
        default=None,
        description="Bottom-start corner radius of the dialog screen in pixels",
    )
    corner_radius_bottom_end: Optional[float] = Field(
        default=None,
        description="Bottom-end corner radius of the dialog screen in pixels",
    )
    animate_on_show: bool = Field(
        default=False,
        description="Whether to play an animation when the dialog appears",
    )
    on_show_animation_duration: Optional[int] = Field(
        default=None, description="Duration of the show animation in milliseconds"
    )
    animate_on_close: bool = Field(
        default=False,
        description="Whether to play an animation when the dialog is closed",
    )
    on_close_animation_duration: Optional[int] = Field(
        default=None, description="Duration of the close animation in milliseconds"
    )

    @staticmethod
    def from_model(model: DialogScreenConfigModel) -> "DialogScreenConfig":
        return DialogScreenConfig(
            fill_max=model.fill_max,
            width=model.width,
            height=model.height,
            top_offset=model.top_offset,
            left_offset=model.left_offset,
            padding_left=model.padding_left,
            padding_right=model.padding_right,
            padding_bottom=model.padding_bottom,
            padding_top=model.padding_top,
            corner_radius_top_start=model.corner_radius_top_start,
            corner_radius_top_end=model.corner_radius_top_end,
            corner_radius_bottom_start=model.corner_radius_bottom_start,
            corner_radius_bottom_end=model.corner_radius_bottom_end,
            animate_on_show=model.animate_on_show,
            on_show_animation_duration=model.on_show_animation_duration,
            animate_on_close=model.animate_on_close,
            on_close_animation_duration=model.on_close_animation_duration,
        )


class DialogItem(BaseResponse):
    """
    Represents a single dialog item which can be shown to users with various content types and display rules.
    """

    id: UniqueId = Field(..., description="Unique identifier for this dialog item.")
    type: DialogType = Field(..., description="Type of dialog content: IMAGE or WEB.")
    web_page_config: Optional[DialogWebPageConfig] = Field(
        default=None, description="Web page content configuration for this dialog item."
    )
    image_config: Optional[DialogImageConfig] = Field(
        default=None, description="Image content configuration for this dialog item."
    )
    screen_config: DialogScreenConfig = Field(
        default_factory=DialogScreenConfig,
        description="Screen layout configuration for rendering this dialog item.",
    )
    interval_type: Optional[DialogIntervalType] = Field(
        default=None,
        description="Time unit to wait before this dialog item can be shown again: DAY or HOUR.",
    )
    interval_value: Optional[int] = Field(
        default=None,
        description="Number of interval units (e.g., 1 day, 2 hours) to wait before showing again.",
    )
    max_show_count: Optional[int] = Field(
        default=None,
        description="Maximum number of times this dialog item is allowed to be shown.",
    )
    is_dismissible: bool = Field(
        default=True,
        description="Indicates whether the dialog item can be manually closed by the user.",
    )

    @staticmethod
    def from_model(id: str, model: DialogModel) -> "DialogItem":
        return DialogItem(
            id=id,
            type=model.type,
            web_page_config=DialogWebPageConfig.from_model(model.web_page_config),
            image_config=DialogImageConfig.from_model(model.image_config),
            screen_config=DialogScreenConfig.from_model(model.screen_config),
            interval_type=model.interval_type,
            interval_value=model.interval_value,
            max_show_count=model.max_show_count,
            is_dismissible=model.is_dismissible,
        )


class ConfigurationResponse(BaseResponse):
    """Represents the app configuration response."""

    tabs: List[AppBottomTab] = Field(
        default_factory=list, description="Bottom tabs for app navigation."
    )
    about_us_url: Optional[str] = Field(
        default=None, description="URL to the 'About Us' page."
    )
    support_numbers: List[SupportNumber] = Field(
        default_factory=list, description="Support contact numbers."
    )
    social_links: List[SocialLink] = Field(
        default_factory=list, description="Social media links."
    )
    copyright_text: Optional[str] = Field(
        default=None, description="Application copyright text."
    )
    terms_conditions_url: Optional[str] = Field(
        default=None, description="URL to 'Terms and Conditions' page."
    )
    privacy_policy_url: Optional[str] = Field(
        default=None, description="URL to the 'Privacy Policy' page."
    )
    refund_policy_url: Optional[str] = Field(
        default=None, description="URL to the 'Refund Policy' page."
    )
    political_template_ids: List[str] = Field(
        default_factory=list, description="IDs for political templates."
    )
    greeting_template_ids: List[str] = Field(
        default_factory=list, description="IDs for greeting templates."
    )
    share_app_image_url: Optional[str] = Field(
        default=None, description="URL of the app's share image."
    )
    share_app_text: Optional[str] = Field(
        default=None, description="Text to share the app."
    )
    is_premium_active: bool = Field(
        default=False, description="Indicates whether Premium is active."
    )
    premium_product_id: Optional[str] = Field(
        default=None, description="Product id for app premium."
    )
    is_admob_active: bool = Field(
        default=False, description="Indicates whether AdMob is active."
    )
    greeting_category_line_count: int = Field(
        default=4, description="The number of lines displayed per greeting category."
    )
    greeting_category_top_most_limit: int = Field(
        default=10,
        description="The maximum number of top-most greeting categories shown.",
    )
    show_payment_carousel: bool = Field(
        default=True,
        description="Whether to show the payment carousel (e.g., for premium plans).",
    )
    show_payment_carousel_index: Optional[int] = Field(
        default=2,
        deprecated=True,
        description="Index of the poster image to display in the payment carousel.",
    )
    payment_carousel_index: Optional[Union[int, List[int]]] = Field(
        default=None,
        description="Index of the poster image to display in the payment carousel.",
    )
    payment_carousel_images: Optional[List[str]] = Field(
        default=None,
        description="List of image URLs to display in the payment carousel.",
    )
    home_screen_dialogs: Optional[List[DialogItem]] = Field(
        default=None, description="List of dialog items to be shown on the home screen."
    )
    app_update_url: Optional[str] = Field(
        default=None, description="URL to redirect users for updating the app."
    )
    min_app_version: Optional[str] = Field(
        default=None, description="Minimum app version required to continue usage."
    )
    show_app_update_dialog: bool = Field(
        default=False,
        description="Flag to show an update dialog when the app is outdated.",
    )
    show_trial_confirm_dialog: bool = Field(
        default=False,
        description="Flag to show a trial confirmation dialog.",
    )
