from datetime import datetime
from pydantic import Field
from ....schemas.responses import BaseResponse


class TokenResponse(BaseResponse):
    """Represents the token information for a user session."""

    token: str = Field(..., description="Access token for the session.")
    token_expires_at: datetime = Field(
        ..., description="Expiration time of the access token."
    )
    refresh_token: str = Field(..., description="Token to renew the access token.")
    refresh_token_expires_at: datetime = Field(
        ..., description="Expiration time of the refresh token."
    )
