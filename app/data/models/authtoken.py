from typing import Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, RemoteEnvironment
from ...core.base import UniqueId


class AuthToken(SoftDeletedEntity):
    """Model representing an Auth token."""

    __collection__ = "authtokens"

    user_id: UniqueId = Field(..., description="User Id for this token")
    login_id: UniqueId = Field(..., description="Login Id for this token")
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Parent identifier associated with the token"
    )
    token_expired_at: datetime = Field(
        ..., description="Timestamp when the token expires"
    )
    refresh_token: str = Field(
        ..., description="Refresh token used to renew the auth token"
    )
    refresh_token_expired_at: datetime = Field(
        ..., description="Timestamp when the refresh token expires"
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the token was created",
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="The last modification timestamp, if any"
    )
    is_active: bool = Field(
        default=True, description="Indicates if the token is active"
    )
    remote_environment: RemoteEnvironment = Field(
        default_factory=lambda: RemoteEnvironment(ip_address="0.0.0.0"),
        description="Environment details of the client associated with this token.",
    )

    class Fields(SoftDeletedEntity.Fields):
        USER_ID = "UserId"
        PARENT_ID = "ParentId"
        TOKEN_EXPIRED_AT = "TokenExpiredAt"
        REFRESH_TOKEN = "RefreshToken"
        REFRESH_TOKEN_EXPIRED_AT = "RefreshTokenExpiredAt"
        CREATED_AT = "CreatedAt"
        MODIFIED_AT = "ModifiedAt"
        IS_ACTIVE = "IsActive"
        REMOTE_ENVIRONMENT = "RemoteEnvironment"
