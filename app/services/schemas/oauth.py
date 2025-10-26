from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime, timezone, timedelta


class JwtPayload:
    def __init__(self, user_id: str, token_id: str, expiry: timedelta) -> None:
        iat = datetime.now(timezone.utc)

        self.jti = token_id
        self.sub = user_id
        self.iat = iat
        self.exp = iat + expiry

    @property
    def token_id(self) -> str:
        return self.jti

    @property
    def user_id(self) -> str:
        return self.sub

    def to_dict(self) -> dict:
        """Convert the JwtPayload instance to a dictionary."""
        return {
            "sub": self.sub,
            "jti": self.jti,
            "iat": int(self.iat.timestamp()),  # Convert datetime to string format
            "exp": int(self.exp.timestamp()),  # Convert datetime to string format
        }

    @classmethod
    def from_dict(cls, data: dict) -> "JwtPayload":
        """Create a JwtPayload instance from a dictionary."""
        if not (token_id := data.get("jti")) or not (user_id := data.get("sub")):
            raise ValueError("Missing required token fields: jti or sub.")

        payload = cls(token_id=token_id, user_id=user_id, expiry=timedelta(0))

        iat_timestamp = data.get("iat")
        exp_timestamp = data.get("exp")

        if iat_timestamp is not None:
            payload.iat = datetime.fromtimestamp(iat_timestamp, tz=timezone.utc)

        if exp_timestamp is not None:
            payload.exp = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)

        return payload


class GoogleCredentialResult(BaseModel):
    """Google sign-in client credentials."""

    web_client_id: Optional[str] = Field(
        default=None, description="Web client ID for Google OAuth"
    )
    android_client_id: Optional[str] = Field(
        default=None, description="Android client ID for Google OAuth"
    )
    request_scope: List[str] = Field(
        default_factory=list, description="List of requested Google OAuth scopes"
    )


class GetLoginResult(BaseModel):
    """Result of checking login availability."""

    is_available: bool = Field(default=False, description="Is login ID available")
    login_id: Optional[str] = Field(default=None, description="Requested login ID")
    user_id: Optional[str] = Field(
        default=None, description="Associated user ID if exists"
    )


class LoginResult(BaseModel):
    """Result returned after successful login."""

    token: str = Field(..., description="Access token")
    token_expired_at: datetime = Field(..., description="Access token expiry time")
    refresh_token: str = Field(..., description="Refresh token")
    refresh_token_expired_at: datetime = Field(
        ..., description="Refresh token expiry time"
    )


class SignupResult(BaseModel):
    """Result returned after successful signup."""

    login_id: str = Field(..., description="Newly created login ID")
    user_id: str = Field(..., description="User ID associated with the login")
