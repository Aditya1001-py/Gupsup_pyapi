from typing import List, Optional, Tuple
from pydantic import BaseModel, Field
from datetime import datetime, timezone, timedelta
from ...schemas.enums import Platform
from ...core.utils import datetime_now


class JwtPayload:
    def __init__(self, user_id: str, token_id: str, expiry: timedelta) -> None:
        iat = datetime_now()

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

    @staticmethod
    def from_dict(data: dict) -> "JwtPayload":
        """Create a JwtPayload instance from a dictionary."""
        if not (token_id := str(data.get("jti"))):
            raise ValueError("Missing required token fields: [jti]")

        if not (user_id := str(data.get("sub"))):
            raise ValueError("Missing required token field: [sub]")

        payload = JwtPayload(token_id=token_id, user_id=user_id, expiry=timedelta())

        iat_timestamp = data.get("iat")
        exp_timestamp = data.get("exp")

        if iat_timestamp is not None:
            payload.iat = datetime.fromtimestamp(iat_timestamp, tz=timezone.utc)

        if exp_timestamp is not None:
            payload.exp = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)

        return payload


class GoogleCredentialResult(BaseModel):
    """Google sign-in client credentials."""

    client_ids: List[Tuple[Platform, str]] = Field(default_factory=list, description="")
    scopes: List[str] = Field(
        default_factory=list, description="List of requested Google OAuth scopes"
    )

    def get_client_id(self, platform: Platform = Platform.COMMON) -> Optional[str]:
        """Return the client_id for the specified platform, or None if not found."""
        return next((cid for plat, cid in self.client_ids if plat == platform), None)


class LoginResult(BaseModel):
    """Result returned after successful login."""

    token: str = Field(..., description="Access token")
    token_expires_at: datetime = Field(..., description="Access token expiry time")
    refresh_token: str = Field(..., description="Refresh token")
    refresh_token_expires_at: datetime = Field(
        ..., description="Refresh token expiry time"
    )
