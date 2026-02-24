from datetime import datetime, timezone
from typing import Optional
from pydantic import Field
from .base import SoftDeletedEntity
from ...core.base import UniqueId


class Language(SoftDeletedEntity):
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
    poster_count: int = Field(
        default=0,
        description="Number of posters or resources available in this language.",
    )
    category_count: int = Field(
        default=0, description="Number of categories associated with this language."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order of the language."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the language was added.",
    )
    created_by: UniqueId = Field(
        ..., description="User ID of the person who added the language."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Last modification timestamp."
    )
    modified_by: Optional[UniqueId] = Field(
        default=None,
        description="User ID of the person who last modified the language.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the language is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        CODE = "Code"
        NAME = "Name"
        ALT_NAME = "AltName"
        DESCRIPTION = "Description"
        ICON_TEXT = "IconText"
        ICON_URL = "IconUrl"
        ALT_ICON_URL = "AltIconUrl"
        BG_IMAGE_URL = "BgImageUrl"
        POSTER_COUNT = "PosterCount"
        CATEGORY_COUNT = "CategoryCount"
        SORTING_ORDER = "SortingOrder"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
