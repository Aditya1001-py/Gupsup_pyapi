from typing import List, Optional
from pydantic import Field
from .base import SoftDeletedEntity, AuditableEntity, EntityBaseModel
from ...core.base import UniqueId


class Tax(SoftDeletedEntity, AuditableEntity):
    """Model representing a tax entity with properties and relationships."""

    __collection__ = "taxes"

    title: str = Field(..., description="Title of the tax.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the tax."
    )
    percentage: float = Field(default=0.0, description="Tax percentage.")
    country_id: Optional[UniqueId] = Field(
        default=None, description="Country ID to differentiate taxes by region."
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the tax record is active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        TITLE = "Title"
        DESCRIPTION = "Description"
        PERCENTAGE = "Percentage"
        COUNTRY_ID = "CountryId"
        IS_ACTIVE = "IsActive"


class TaxGroup(SoftDeletedEntity, AuditableEntity):
    """Model representing a tax group with properties and relationships."""

    __collection__ = "taxgroups"

    title: str = Field(..., description="The title of the tax group.")
    description: Optional[str] = Field(
        default=None, description="A detailed description of the tax group."
    )
    tax_ids: List[UniqueId] = Field(
        default_factory=list, description="A list of associated tax IDs."
    )
    country_id: Optional[UniqueId] = Field(
        default=None, description="Country ID to differentiate tax groups by region."
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the tax group is currently active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        TITLE = "Title"
        DESCRIPTION = "Description"
        TAX_IDS = "TaxIds"
        COUNTRY_ID = "CountryId"
        IS_ACTIVE = "IsActive"


class TaxItem(EntityBaseModel):
    """Tax item configuration model."""

    id: str = Field(..., description="Unique identifier for the tax item")
    title: str = Field(..., description="Name of the tax item")
    percentage: float = Field(..., description="Tax percentage value")

    class F:
        """Field constants for database operations or references."""

        ID = "Id"
        TITLE = "Title"
        PERCENTAGE = "Percentage"
