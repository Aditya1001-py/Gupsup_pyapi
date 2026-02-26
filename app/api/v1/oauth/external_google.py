from typing import Optional
from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from google.oauth2 import id_token as google_token
from google.auth.transport import requests as google_requests
from google.auth.exceptions import GoogleAuthError
from ....schemas.commands import BaseCommand
from ....schemas.enums import AuthProvider
from ....schemas.base import CampaignTrackingModel
from ....core.base import UniqueId, BaseCommandHandler
from ....services.oauth import IOAuthService, OAuthError
from ....data.models.user import User
from ....data.repository import Repository

from .base import TokenResponse

_LOGGER = getLogger(__name__)


class GoogleOAuthCommand(BaseCommand):
    """
    Request body schema for authenticating a user via Google OAuth.

    This command carries the ID token received from Google's OAuth flow,
    which is verified to authenticate or register the user.

    Attributes:
      - id_token (str): The Google-issued ID token used for verifying the user's identity.
    """

    id_token: str = Field(
        ...,
        description="Google-issued ID token used to verify and authenticate the user.",
    )
    referral_code: Optional[str] = Field(default=None, description="")
    campaign: Optional[CampaignTrackingModel] = Field(default=None, description="")


class GoogleOAuthResponse(TokenResponse):
    """Represents the response for a Google OAuth authentication."""

    name: str = Field(..., description="Full name of the user.")
    user_id: str = Field(..., description="Unique user identifier.")
    login_id: str = Field(..., description="Unique login identifier.")


class GoogleOAuthCommandHandler(BaseCommandHandler):
    def __init__(
        self, oauth_service: IOAuthService, user_repo: Repository[User]
    ) -> None:
        self._oauth_service = oauth_service
        self._user_repo = user_repo

    async def handle(self, command: GoogleOAuthCommand) -> GoogleOAuthResponse:
        """
        Handles Google OAuth login or signup.

        Args:
          command (GoogleOAuthCommand): The command containing the Google ID token.

        Returns:
          GenericResult[GoogleOAuthResponse]: The result with the token details or an error message.
        """
        try:
            # Fetch Google credentials
            google_credential = await self._oauth_service.get_google_credential_async()
            verify_result = google_token.verify_oauth2_token(
                id_token=command.id_token,
                request=google_requests.Request(),
                audience=google_credential.get_client_id(),
            )

            google_user_id = verify_result.get("sub")
            google_email_id = verify_result.get("email")
            if not google_email_id or not google_user_id:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Google authentication failed: missing email or user ID.",
                )

            google_user_name = verify_result.get("name", "Guest")
            login_exists = await self._oauth_service.get_login_async(
                AuthProvider.GOOGLE, google_email_id
            )

            if not login_exists:
                user_doc = await self._user_repo.get_async_collection().find_one(
                    {User.F.EMAIL_ID: google_email_id, User.F.DELETED: False},
                    {User.F.ID: 1},
                )

                if user_doc and (user_id := user_doc.get(User.F.ID)):
                    login_id = await self._oauth_service.add_login_async(
                        user_id=UniqueId(user_id),
                        provider=AuthProvider.GOOGLE,
                        provider_key=google_email_id,
                        provider_external_id=google_user_id,
                    )
                else:
                    # New user, perform signup
                    user_id, login_id = await self._oauth_service.signup_async(
                        provider=AuthProvider.GOOGLE,
                        provider_key=google_email_id,
                        provider_external_id=google_user_id,
                        name=google_user_name,
                        email_id=google_email_id,
                        email_verified=verify_result.get("email_verified", False),
                        referral_code=command.referral_code,
                        campaign=command.campaign,
                        check_provider=False,
                    )
            else:
                login_id, user_id = login_exists

            # Perform login
            login_result = await self._oauth_service.login_async(login_id, user_id)
            return GoogleOAuthResponse(
                token=login_result.token,
                token_expires_at=login_result.token_expires_at,
                refresh_token=login_result.refresh_token,
                refresh_token_expires_at=login_result.refresh_token_expires_at,
                name=google_user_name,
                login_id=str(login_id),
                user_id=str(user_id),
            )

        except GoogleAuthError as exc:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail=[
                    "Google authentication failed. Please try again or contact support if the problem persists.",
                    str(exc),
                ],
            )

        except OAuthError as exc:
            raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=exc.messages)

        except Exception as exc:
            _LOGGER.exception("An error occurred during authentication.")

            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An error occurred during authentication. Please try again later.",
                    str(exc),
                ],
            )
