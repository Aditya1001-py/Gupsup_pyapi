from typing import Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity
from ...core.base import UniqueId


class Role(SoftDeletedEntity):
    """Model representing a role in the system, including its properties and relationships."""

    __collection__ = "roles"

    name: str = Field(..., description="Name of the role.")
    description: str = Field(..., description="Description of the role.")
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the parent role, if any."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the role was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created this role."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the role was last modified, if any."
    )
    modified_by: Optional[UniqueId] = Field(
        default=None, description="Identifier of the user who last modified this role."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the role is currently active."
    )
    is_read_only: bool = Field(
        default=False,
        description="Indicates if the role is read-only and cannot be modified.",
    )

    class Fields(SoftDeletedEntity.Fields):

        NAME = "Name"
        DESCRIPTION = "Description"
        PARENT_ID = "ParentId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
        IS_READ_ONLY = "IsReadOnly"


class RoleClaim(SoftDeletedEntity):
    """Model representing a role claim, linking a role to a claim in the system."""

    __collection__ = "roleclaims"

    role_id: UniqueId = Field(
        ..., description="Identifier of the role associated with the claim."
    )
    claim_id: UniqueId = Field(
        ..., description="Identifier of the claim associated with the role."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the role claim was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created the role claim."
    )
    modified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the role claim was last modified, if any.",
    )
    modified_by: Optional[UniqueId] = Field(
        default=None,
        description="Identifier of the user who last modified the role claim, if any.",
    )

    class Fields(SoftDeletedEntity.Fields):
        ROLE_ID = "RoleId"
        CLAIM_ID = "ClaimId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
