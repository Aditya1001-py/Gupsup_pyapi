from typing import Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, RequestEnvironment
from ...core.base import UniqueId
from ...core.utils import datetime_now


class AuthToken(SoftDeletedEntity):
    """Model representing an authentication token used for user authentication and session management."""

    __collection__ = "authtokens"

    user_id: UniqueId = Field(
        ..., description="Unique ObjectId of the user associated with this token"
    )
    login_id: UniqueId = Field(
        ...,
        description="Unique ObjectId of the login session associated with this token",
    )
    parent_id: Optional[UniqueId] = Field(
        default=None, description="ObjectId of the parent token, if applicable"
    )
    token_expires_at: datetime = Field(
        ..., description="Timestamp when the token expires"
    )
    refresh_token: str = Field(
        ..., description="Refresh token used to renew the auth token"
    )
    refresh_token_expires_at: datetime = Field(
        ..., description="Timestamp when the refresh token expires"
    )
    created_at: datetime = Field(
        default_factory=datetime_now,
        description="Timestamp when the token was created",
    )
    updated_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the token was last updated"
    )
    updated_by: Optional[UniqueId] = Field(
        default=None, description="ObjectId of the user who last updated this token"
    )
    is_active: bool = Field(
        default=True, description="Indicates if the token is active"
    )
    request_environment: RequestEnvironment = Field(
        default_factory=lambda: RequestEnvironment(ip_address="0.0.0.0"),
        description="Environment details of the client associated with this token.",
    )

    class F(SoftDeletedEntity.F):
        USER_ID = "UserId"
        LOGIN_ID = "LoginId"
        PARENT_ID = "ParentId"
        TOKEN_EXPIRES_AT = "TokenExpiresAt"
        REFRESH_TOKEN = "RefreshToken"
        REFRESH_TOKEN_EXPIRES_AT = "RefreshTokenExpiresAt"
        CREATED_AT = "CreatedAt"
        UPDATED_AT = "UpdatedAt"
        UPDATED_BY = "UpdatedBy"
        IS_ACTIVE = "IsActive"
        REQUEST_ENVIRONMENT = "RequestEnvironment"
