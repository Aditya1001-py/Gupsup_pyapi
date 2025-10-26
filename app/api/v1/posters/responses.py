from datetime import datetime
from pydantic import Field, PrivateAttr
from typing import List, Optional
from ....schemas.responses import BaseResponse
from ....models.iconicleader import IconicLeaderImageType
from ....models.poster import (
    PosterType,
    PosterTemplateConfigModelOld,
    PosterTemplateConfigTextShadowOptionModel,
    PosterTemplateConfigTextOptionModel,
    PosterTemplateConfigProfileImageOptionModel,
)
from ....enums.common import TextAlignment


class TemplateConfigTextShadowOption(BaseResponse):
    """Shadow styling options for text elements."""

    blur: Optional[float] = Field(default=None, description="Blur radius of the shadow")
    color: Optional[str] = Field(default=None, description="Color of the shadow")
    x_offset: Optional[int] = Field(
        default=None, description="Horizontal offset of the shadow"
    )
    y_offset: Optional[int] = Field(
        default=None, description="Vertical offset of the shadow"
    )

    @classmethod
    def from_model(cls, model: PosterTemplateConfigTextShadowOptionModel):
        if not model:
            return None
        return cls(
            blur=model.blur,
            color=model.color,
            x_offset=model.x_offset,
            y_offset=model.y_offset,
        )


class TemplateConfigTextOption(BaseResponse):
    """Text styling options for name or designation."""

    font_size: Optional[int] = Field(default=None, description="Font size of the text")
    font_family: Optional[str] = Field(
        default=None, description="Font family of the text"
    )
    font_weight: Optional[int] = Field(
        default=None, description="Font weight (e.g., 400 for normal, 700 for bold)"
    )
    text_color: Optional[str] = Field(
        default=None, description="Text color in hex or named format"
    )
    letter_spacing: Optional[int] = Field(
        default=None, description="Spacing between letters"
    )
    top_offset: Optional[int] = Field(
        default=None, description="Top offset for positioning"
    )
    left_offset: Optional[int] = Field(
        default=None, description="Left offset for positioning"
    )
    text_alignment: Optional[TextAlignment] = Field(default=None, description="")
    shadow_enabled: bool = Field(
        default=False, description="Enable or disable shadow effect"
    )
    shadow_option: Optional[TemplateConfigTextShadowOption] = Field(
        None, description="Shadow effect configuration"
    )
    min_width: Optional[int] = Field(
        default=None, description="Left offset for positioning"
    )
    max_width: Optional[int] = Field(
        default=None, description="Left offset for positioning"
    )
    multi_line: bool = Field(default=False, description="Left offset for positioning")

    @classmethod
    def from_model(cls, model: PosterTemplateConfigTextOptionModel):
        if not model:
            return None
        return cls(
            font_size=model.font_size,
            font_family=model.font_family,
            font_weight=model.font_weight,
            text_color=model.text_color,
            letter_spacing=model.letter_spacing,
            top_offset=model.top_offset,
            left_offset=model.left_offset,
            text_alignment=model.text_alignment,
            shadow_enabled=model.shadow_enabled or False,
            shadow_option=(
                TemplateConfigTextShadowOption.from_model(model.shadow_option)
                if model.shadow_option
                else None
            ),
            min_width=model.min_width,
            max_width=model.max_width,
            multi_line=model.multi_line,
        )


class TemplateConfigProfileImageOption(BaseResponse):
    """Profile image styling and positioning."""

    top_offset: Optional[int] = Field(
        default=None, description="Top offset for image placement"
    )
    left_offset: Optional[int] = Field(
        default=None, description="Left offset for image placement"
    )
    image_size: Optional[int] = Field(
        default=None, description="Size of the profile image"
    )
    border_radius: Optional[int] = Field(
        default=None, description="Border radius for rounding image corners"
    )
    border_color: Optional[str] = Field(
        default=None, description="Color of the image border"
    )
    border_width: Optional[int] = Field(
        default=None, description="Width of the image border"
    )

    @classmethod
    def from_model(cls, model: PosterTemplateConfigProfileImageOptionModel):
        if not model:
            return None
        return cls(
            top_offset=model.top_offset,
            left_offset=model.left_offset,
            image_size=model.image_size,
            border_radius=model.border_radius,
            border_color=model.border_color,
            border_width=model.border_width,
        )


class TemplateConfig(BaseResponse):
    """Root model for poster template configuration."""

    profile_option: Optional[TemplateConfigProfileImageOption] = Field(
        None, description="Profile image configuration"
    )
    name_option: Optional[TemplateConfigTextOption] = Field(
        None, description="Text configuration for the name field"
    )
    designation_option: Optional[TemplateConfigTextOption] = Field(
        None, description="Text configuration for the designation field"
    )

    @classmethod
    def from_model(cls, model: PosterTemplateConfigModelOld):
        if not model:
            return None
        return cls(
            profile_option=(
                TemplateConfigProfileImageOption.from_model(model.profile_option)
                if model.profile_option
                else None
            ),
            name_option=(
                TemplateConfigTextOption.from_model(model.name_option)
                if model.name_option
                else None
            ),
            designation_option=(
                TemplateConfigTextOption.from_model(model.designation_option)
                if model.designation_option
                else None
            ),
        )


class PaginatedItem(BaseResponse):
    _template_category_ids: List[str] = PrivateAttr(default_factory=list)

    id: str = Field(..., description="Unique identifier for the poster.")
    type: PosterType = Field(PosterType.PHOTO, description="Type of poster")
    title: str = Field(..., description="Title of the poster.")
    description: Optional[str] = Field(
        default=None, description="Description of the poster."
    )
    poster_url: Optional[str] = Field(
        default=None, description="URL associated with the poster content."
    )
    video_url: Optional[str] = Field(
        default=None, description="URL to stream the video."
    )
    video_download_url: Optional[str] = Field(
        default=None, description="URL to download the video."
    )
    allow_leaders: bool = Field(
        default=False, description="Indicates whether iconic leader images are allowed."
    )
    leaders_limit: Optional[int] = Field(
        default=None,
        description="Maximum number of iconic leader images that can be included.",
    )
    leaders_image_type: Optional[IconicLeaderImageType] = Field(
        default=None, description="Type of iconic leader images allowed."
    )
    template_ids: List[str] = Field(
        default_factory=list, description="List of associated template IDs."
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the poster was created."
    )
    published_at: datetime = Field(
        ..., description="Timestamp when the poster was published."
    )
    template_config: Optional[TemplateConfig] = Field(
        default=None, description="Poster template configuration."
    )
    is_premium: bool = Field(
        default=True,
        description="Indicates whether the feature is accessible only to premium members.",
    )
