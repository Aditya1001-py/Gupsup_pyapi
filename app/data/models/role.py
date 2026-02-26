from typing import Optional
from pydantic import Field
from .base import SoftDeletedEntity, AuditableEntity
from ...core.base import UniqueId


class Role(SoftDeletedEntity, AuditableEntity):
    """Model representing a role in the system, including its properties and relationships."""

    __collection__ = "roles"

    name: str = Field(
        ..., description="Unique name of the role (e.g., 'Admin', 'User', 'Manager')."
    )
    description: str = Field(
        ..., description="Detailed description of the role's purpose and permissions."
    )
    parent_id: Optional[UniqueId] = Field(
        default=None,
        description="ObjectId of the parent role for hierarchical role structure.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the role is currently active."
    )
    is_read_only: bool = Field(
        default=False,
        description="Indicates if the role is read-only and cannot be modified.",
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Role model."""

        NAME = "Name"
        DESCRIPTION = "Description"
        PARENT_ID = "ParentId"
        IS_ACTIVE = "IsActive"
        IS_READ_ONLY = "IsReadOnly"


class RoleClaim(SoftDeletedEntity, AuditableEntity):
    """Model representing a role claim, linking a role to a claim in the system."""

    __collection__ = "roleclaims"

    role_id: UniqueId = Field(
        ..., description="ObjectId of the role associated with the claim."
    )
    claim_id: UniqueId = Field(
        ..., description="ObjectId of the claim associated with the role."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for RoleClaim model."""

        ROLE_ID = "RoleId"
        CLAIM_ID = "ClaimId"
