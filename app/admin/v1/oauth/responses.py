from datetime import datetime
from typing import Optional
from pydantic import Field

from ....core.base import UniqueId
from ....schemas.responses import BaseResponse


class TokenResponse(BaseResponse):
    """
    Response schema containing access and refresh tokens for a user session.
    """

    token: str = Field(
        ..., description="Access token used for authenticated API requests."
    )
    token_expired_at: datetime = Field(
        ..., description="Expiration datetime of the access token."
    )
    refresh_token: str = Field(
        ..., description="Token used to obtain a new access token."
    )
    refresh_token_expired_at: datetime = Field(
        ..., description="Expiration datetime of the refresh token."
    )


class VerifyPhoneResponse(BaseResponse):
    """
    Represents the response returned upon a successful phone-based sign-in.
    """

    request_id: UniqueId = Field(
        ..., description="Unique identifier for the phone sign-in request."
    )
    otp: Optional[str] = Field(
        default=None,
        description="One-time password sent to the user's phone. May be null in production environments.",
    )
    expired_at: datetime = Field(
        ..., description="Timestamp (UTC) indicating when the OTP will expire."
    )
    resend_remains: int = Field(
        default=3, description="Number of allowed OTP resend attempts remaining."
    )
    otp_length: int = Field(
        default=6, description="Length of the one-time password (OTP)."
    )
    otp_resend_interval: int = Field(
        default=30,
        description="Minimum time interval in seconds before the OTP can be resent.",
    )


class SigninResponse(TokenResponse):
    """
    Response schema for successful sign-in, including token data and user identifiers.
    """

    user_id: UniqueId = Field(
        ..., description="Unique identifier of the authenticated user."
    )
    login_id: UniqueId = Field(
        ..., description="Unique identifier of the current login session."
    )
