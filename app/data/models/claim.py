from enum import Enum
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity


class ClaimType(Enum):
    """Enum representing the type of the auth claim."""

    UNKNOWN = 0
    PERMISSION = 100


class Claim(SoftDeletedEntity):
    """Model representing an auth claim."""

    __collection__ = "claims"

    type_id: int = Field(
        default=ClaimType.UNKNOWN.value,
        description="List of types associated with the claim",
    )
    value: str = Field(..., description="Value associated with the claim")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the claim was created",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the claim is active"
    )

    @property
    def claim_type(self) -> ClaimType:
        return ClaimType(self.type_id)

    @claim_type.setter
    def claim_type(self, _type: ClaimType):
        self.type_id = _type.value

    class Fields(SoftDeletedEntity.Fields):
        TYPE_ID = "TypeId"
        VALUE = "Value"
        CREATED_AT = "CreatedAt"
        IS_ACTIVE = "IsActive"
