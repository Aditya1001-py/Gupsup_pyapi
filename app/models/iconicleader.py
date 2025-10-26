from enum import Enum
from typing import List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, DfxBaseModel


class IconicLeaderImageType(Enum):
    """
    Enum for specifying the image types of an iconic leader.

    This enum defines the possible shapes for leader images, such as circular, rectangular, or square.

    Attributes:
      Circle (int): Represents a circular image (value 100).
      Rectangle (int): Represents a rectangular image (value 101).
      Square (int): Represents a square image (value 102).
    """

    CIRCLE = 100
    RECTANGLE = 101
    SQUARE = 102


class IconicLeaderImage(DfxBaseModel):
    """Model for defining an image of an iconic leader."""

    type_id: int = Field(
        default=IconicLeaderImageType.RECTANGLE.value, description="Type of the image."
    )
    image_url: str = Field(..., description="URL of the image.")

    @property
    def image_type(self) -> IconicLeaderImageType:
        return IconicLeaderImageType(self.type_id)

    @image_type.setter
    def image_type(self, _type: IconicLeaderImageType):
        self.type_id = _type.value

    class Fields:
        """Field constants for database mapping."""

        TYPE_ID = "TypeId"
        IMAGE_URL = "ImageUrl"


class IconicLeader(SoftDeletedEntity):
    """Model representing an iconic leader, including its properties and relationships."""

    __collection__ = "iconicleaders"

    name: Optional[str] = Field(default=None, description="Name of the iconic leader.")
    images: List[IconicLeaderImage] = Field(
        default_factory=list, description="List of images related to the iconic leader."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for the iconic leader."
    )
    is_public: bool = Field(
        default=False, description="Indicates whether this leader's details are public."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the leader was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this iconic leader."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the leader was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this iconic leader.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the iconic leader is active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database and UI mapping."""

        NAME = "Name"
        IMAGES = "Images"
        SORTING_ORDER = "SortingOrder"
        IS_PUBLIC = "IsPublic"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
