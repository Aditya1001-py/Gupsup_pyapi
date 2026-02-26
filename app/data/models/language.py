from typing import Optional
from pydantic import Field
from .base import SoftDeletedEntity, AuditableEntity


class Language(SoftDeletedEntity, AuditableEntity):
    """Model representing a language entity."""

    __collection__ = "languages"

    code: str = Field(..., description="Unique language code (e.g., 'en', 'hi').")
    name: str = Field(..., description="Name of the language (e.g., English, Hindi).")
    alt_name: Optional[str] = Field(
        default=None, description="Alternate or localized name of the language."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description or notes about the language."
    )
    icon_text: Optional[str] = Field(
        default=None, description="Text abbreviation or emoji used as a language icon."
    )
    icon_url: Optional[str] = Field(
        default=None, description="URL for the icon representing the language."
    )
    alt_icon_url: Optional[str] = Field(
        default=None, description="URL for the icon representing the language."
    )
    bg_image_url: Optional[str] = Field(
        default=None, description="Background image URL for the language theme."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order of the language."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the language is currently active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        CODE = "Code"
        NAME = "Name"
        ALT_NAME = "AltName"
        DESCRIPTION = "Description"
        ICON_TEXT = "IconText"
        ICON_URL = "IconUrl"
        ALT_ICON_URL = "AltIconUrl"
        BG_IMAGE_URL = "BgImageUrl"
        SORTING_ORDER = "SortingOrder"
        IS_ACTIVE = "IsActive"
