from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....schemas.commands import BaseCommand
from ....core.base import BaseCommandHandler
from ....core.utils import datetime_now
from ....services.oauth import IOAuthService, JwtPayload, OAuthError
from ....data.repository import Repository
from ....data.models.authtoken import AuthToken
from .base import TokenResponse

_LOGGER = getLogger(__name__)


class RefreshTokenCommand(BaseCommand):
    """
    Request body schema for refreshing an OAuth access token.

    This command includes the current access token and the corresponding refresh token,
    which are used to request a new token pair from the authentication system.

    Attributes:
      - token (str): The access token previously issued to the user.
      - refresh_token (str): The associated refresh token used to renew access.
    """

    token: str = Field(..., description="Previously issued access token.")
    refresh_token: str = Field(
        ..., description="Refresh token used to renew the access token."
    )


class RefreshTokenCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        oauth_service: IOAuthService,
        authtoken_repo: Repository[AuthToken],
    ) -> None:
        self._oauth_service = oauth_service
        self._authtoken_repo = authtoken_repo

    async def handle(self, command: RefreshTokenCommand) -> TokenResponse:
        """
        Handles refreshing the OAuth token.

        Args:
          command (RefreshTokenCommand): The command containing the current token.

        Returns:
          TokenResponse: The result with the new token details.

        Raises:
          HTTPException: If token validation fails or refresh operation encounters an error.
        """
        try:
            # Decode the JWT token without verifying expiration
            is_valid_token, token_payload = self._oauth_service.decode_jwt_token(
                token=command.token, verify_exp=False
            )

            if not is_valid_token or not isinstance(token_payload, JwtPayload):
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail=[
                        "JWT token validation failed. Ensure the token is correct and valid.",
                        str(token_payload),
                    ],
                )

            # Fetch the auth token from the repository
            authtoken = await self._authtoken_repo.get_by_id_async(
                token_payload.token_id, False
            )
            if not authtoken or not authtoken.is_active:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Invalid token. No matching token found in the system.",
                )

            # Validate the user associated with the token
            if str(authtoken.user_id) != str(token_payload.user_id):
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Invalid token. The user does not match. Please log in again.",
                )

            # Check token status and expiration
            now = datetime_now()
            if now > authtoken.refresh_token_expires_at:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Your token is either inactive or expired. Please log in again.",
                )

            await self._authtoken_repo.get_async_collection().update_one(
                {AuthToken.F.ID: authtoken.id},
                {
                    "$set": {
                        AuthToken.F.UPDATED_AT: now,
                        AuthToken.F.IS_ACTIVE: False,
                    }
                },
            )

            authtoken, token = await self._oauth_service.create_authtoken_async(
                user_id=token_payload.user_id,
                login_id=authtoken.login_id,
                parent_id=authtoken.id,
            )

            return TokenResponse(
                token=token,
                token_expires_at=authtoken.token_expires_at,
                refresh_token=authtoken.refresh_token,
                refresh_token_expires_at=authtoken.refresh_token_expires_at,
            )

        except OAuthError as exc:
            raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=exc.messages)

        except HTTPException:
            raise

        except Exception as e:
            _LOGGER.exception("Unexpected error during token refresh operation")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An error occurred while refreshing the token. Please try again later.",
                    str(e),
                ],
            )
