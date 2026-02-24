from typing import List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, EntityBaseModel
from ...core.base import UniqueId


class Tax(SoftDeletedEntity):
    """Model representing a tax entity with properties and relationships."""

    __collection__ = "taxes"

    title: str = Field(..., description="Title of the tax.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the tax."
    )
    percentage: float = Field(default=0.0, description="Tax percentage.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the tax record was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this tax record."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the tax record was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this tax record.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the tax record is active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        TITLE = "Title"
        DESCRIPTION = "Description"
        PERCENTAGE = "Percentage"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class TaxGroup(SoftDeletedEntity):
    """Model representing a tax group with properties and relationships."""

    __collection__ = "taxgroups"

    title: str = Field(..., description="The title of the tax group.")
    description: Optional[str] = Field(
        default=None, description="A detailed description of the tax group."
    )
    tax_ids: List[str] = Field(
        default_factory=list, description="A list of associated tax IDs."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="The timestamp when the tax group was created.",
    )
    created_by: str = Field(
        ..., description="The identifier of the user who created this tax group."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="The timestamp when the tax group was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="The identifier of the user who last modified this tax group.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the tax group is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        TITLE = "Title"
        DESCRIPTION = "Description"
        TAX_IDS = "TaxIds"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class TaxItem(EntityBaseModel):
    id: UniqueId = Field(..., description="Unique identifier for the tax item")
    title: str = Field(..., description="Name of the tax item")
    percentage: float = Field(..., description="Tax percentage value")
