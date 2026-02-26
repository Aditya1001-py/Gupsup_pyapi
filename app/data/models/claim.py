from enum import Enum
from datetime import datetime
from pydantic import Field
from .base import SoftDeletedEntity
from ...core.utils import datetime_now


class ClaimType(Enum):
    """Enum representing the type of the auth claim."""

    UNKNOWN = 0
    PERMISSION = 100


class Claim(SoftDeletedEntity):
    """Model representing an auth claim."""

    __collection__ = "claims"

    type_id: int = Field(
        default=ClaimType.UNKNOWN.value,
        description="Type of the claim (e.g., PERMISSION, UNKNOWN)",
    )
    value: str = Field(..., description="Value associated with the claim")
    is_active: bool = Field(
        default=True, description="Indicates if the claim is active"
    )
    created_at: datetime = Field(
        default_factory=datetime_now,
        description="Timestamp when the claim was created",
    )

    @property
    def claim_type(self) -> ClaimType:
        return ClaimType(self.type_id)

    @claim_type.setter
    def claim_type(self, _type: ClaimType):
        self.type_id = _type.value

    class F(SoftDeletedEntity.F):
        TYPE_ID = "TypeId"
        VALUE = "Value"
        IS_ACTIVE = "IsActive"
        CREATED_AT = "CreatedAt"
