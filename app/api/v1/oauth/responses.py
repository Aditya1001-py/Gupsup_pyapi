from datetime import datetime
from typing import List, Optional
from pydantic import Field

from ....schemas.responses import BaseResponse, LanguageModelResponse


class ConfigurationResponse(BaseResponse):
    """
    Configuration for the authentication screen, including visual and integration settings.
    """

    title: Optional[str] = Field(
        default=None, description="Main heading of the authentication screen."
    )
    description: Optional[str] = Field(
        default=None, description="Subtitle or additional details for the screen."
    )
    background_url: Optional[str] = Field(
        default=None, description="URL of the background image."
    )
    terms_conditions_url: Optional[str] = Field(
        default=None, description="URL for 'Terms and Conditions'."
    )
    privacy_policy_url: Optional[str] = Field(
        default=None, description="URL for 'Privacy Policy'."
    )
    google_web_client_id: str = Field(
        ..., description="Client ID for Google web authentication."
    )
    google_android_client_id: str = Field(
        ..., description="Client ID for Google Android authentication."
    )
    google_request_scope: List[str] = Field(
        default_factory=list, description="OAuth scopes for Google authentication."
    )


class TokenResponse(BaseResponse):
    """
    Represents the token information for a user session.
    """

    token: str = Field(..., description="Access token for the session.")
    token_expired_at: datetime = Field(
        ..., description="Expiration time of the access token."
    )
    refresh_token: str = Field(..., description="Token to renew the access token.")
    refresh_token_expired_at: datetime = Field(
        ..., description="Expiration time of the refresh token."
    )


class GoogleOAuthResponse(TokenResponse):
    """
    Represents the response for a Google OAuth authentication.
    """

    name: str = Field(..., description="Full name of the user.")
    user_id: str = Field(..., description="Unique user identifier.")
    login_id: str = Field(..., description="Unique login identifier.")
    is_signup: bool = Field(
        default=True, description="Indicates if this is a new signup."
    )
    is_state_selected: bool = Field(
        default=False, description="Indicates if a state is selected."
    )
    is_language_selected: bool = Field(
        default=False, description="Indicates if a state is selected."
    )
    language: Optional[LanguageModelResponse] = Field(
        default=None,
        description="Language metadata associated with the resource, if available.",
    )
