from datetime import datetime
from typing import Optional
from pydantic import Field
from ...core.utils import datetime_now
from .base import SoftDeletedEntity, AuditableEntity
from ...core.base import UniqueId


class ApiKey(SoftDeletedEntity, AuditableEntity):
    """Model representing an API key for basic authentication."""

    __collection__ = "apikeys"

    user_id: UniqueId = Field(
        ..., description="Reference to the user who owns this API key."
    )
    name: str = Field(
        ..., description="Descriptive name for the API key (e.g., 'Mobile App Key')."
    )
    key_id: str = Field(..., description="The public API key identifier.")
    key_secret: str = Field(
        ..., description="The secret key used for authentication (hashed)."
    )

    expires_at: Optional[datetime] = Field(
        default=None,
        description="Expiration datetime for the API key. If None, the key never expires.",
    )

    last_used_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when this API key was last used for authentication.",
    )

    is_active: bool = Field(
        default=True,
        description="Whether the API key is currently active and can be used.",
    )

    allowed_ips: Optional[list[str]] = Field(
        default=None,
        description="List of IP addresses allowed to use this key. If None, any IP is allowed.",
    )

    @property
    def is_expired(self) -> bool:
        """Check if the API key has expired."""
        if self.expires_at is None:
            return False
        return datetime_now() > self.expires_at

    @property
    def is_valid(self) -> bool:
        """Check if the API key is valid (active and not expired)."""
        return self.is_active and not self.is_expired and not self.deleted

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        USER_ID = "UserId"
        NAME = "Name"
        KEY_ID = "KeyId"
        KEY_SECRET = "KeySecret"
        EXPIRES_AT = "ExpiresAt"
        LAST_USED_AT = "LastUsedAt"
        IS_ACTIVE = "IsActive"
        ALLOWED_IPS = "AllowedIps"
