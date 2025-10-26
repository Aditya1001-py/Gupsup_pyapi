from datetime import datetime, timezone
from typing import Optional
from google.oauth2 import id_token as google_token
from google.auth.transport import requests as google_requests
from google.auth.exceptions import GoogleAuthError
from ....core.logging import get_logger
from ....core.base import BaseCommandHandler
from ....services.oauth import IOAuthService
from ....services.schemas.oauth import JwtPayload
from ....services.language import ILanguageService
from ....models.authtoken import AuthToken
from ....models.user import UserExtendedAttribute, UserPoliticalParty
from ....models.language import Language
from ....dtos.common import GenericResult
from ....enums.common import AuthProvider
from ....db.repository import Repository
from ....helpers.mixpanel import IMixpanelClient, MixpanelEvents
from ....schemas.responses import LanguageModelResponse
from .commands import GoogleOAuthCommand, RefreshTokenCommand
from .responses import GoogleOAuthResponse, TokenResponse


_LOGGER = get_logger(__name__)


class GoogleOAuthCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        oauth_service: IOAuthService,
        user_attribute_repo: Repository[UserExtendedAttribute],
        user_party_repo: Repository[UserPoliticalParty],
        language: ILanguageService,
        mixpanel: IMixpanelClient,
    ) -> None:
        self._oauth_service = oauth_service
        self._user_attribute_repo = user_attribute_repo
        self._user_party_repo = user_party_repo
        self._language = language
        self._mixpanel = mixpanel

    async def handle(
        self, command: GoogleOAuthCommand
    ) -> GenericResult[GoogleOAuthResponse]:
        """
        Handles Google OAuth login or signup.

        Args:
          command (GoogleOAuthCommand): The command containing the Google ID token.

        Returns:
          GenericResult[GoogleOAuthResponse]: The result with the token details or an error message.
        """
        try:
            # Fetch Google credentials
            google_credential = await self._oauth_service.get_google_credential()
            if not google_credential.succeeded or google_credential.data is None:
                return GenericResult.fail(google_credential.messages)

            # Verify Google ID token
            verify_result = google_token.verify_oauth2_token(
                id_token=command.id_token,
                request=google_requests.Request(),
                audience=google_credential.data.web_client_id,
            )

            if not (google_user_id := verify_result.get("sub")):
                raise ValueError("Google User ID (sub) is missing or invalid.")

            google_user_name = verify_result.get("name", "Guest")

            # Check if user login exists
            user_login = await self._oauth_service.get_login_async(
                AuthProvider.GOOGLE, google_user_id
            )
            if not user_login.succeeded or user_login.data is None:
                return GenericResult.fail(user_login.messages)

            language_model: Optional[LanguageModelResponse] = None
            is_signup, is_language_selected = True, False
            if user_login.data.is_available:
                # Existing user
                login_id, user_id = user_login.data.login_id, user_login.data.user_id
                cursor = self._user_attribute_repo.get_async_collection().find(
                    {
                        UserExtendedAttribute.Fields.KEY: {
                            "$in": [
                                UserExtendedAttribute.Keys.IS_SIGNUP_COMPLETED,
                                UserExtendedAttribute.Keys.ACTIVE_LANGUAGE_ID,
                            ]
                        },
                        UserExtendedAttribute.Fields.IS_ACTIVE: True,
                        UserExtendedAttribute.Fields.ENTITY_ID: user_id,
                    },
                    {
                        UserExtendedAttribute.Fields.ID: 1,
                        UserExtendedAttribute.Fields.KEY: 1,
                        UserExtendedAttribute.Fields.BOOLEAN: 1,
                        UserExtendedAttribute.Fields.TEXT: 1,
                    },
                )
                entities = await cursor.to_list(None)
                is_signup = not any(
                    x.get(UserExtendedAttribute.Fields.KEY)
                    == UserExtendedAttribute.Keys.IS_SIGNUP_COMPLETED
                    and x.get(UserExtendedAttribute.Fields.BOOLEAN) is True
                    for x in entities
                )

                language_id = next(
                    (
                        lang_id
                        for x in entities
                        if x.get(UserExtendedAttribute.Fields.KEY)
                        == UserExtendedAttribute.Keys.ACTIVE_LANGUAGE_ID
                        and (lang_id := x.get(UserExtendedAttribute.Fields.TEXT))
                    ),
                    None,
                )

                if language_id is not None:
                    if (
                        (
                            lang_result := await self._language.get_language(
                                id=language_id, bypass_cache=True
                            )
                        )
                        and lang_result.succeeded
                        and lang_result.data
                    ):
                        is_language_selected = True
                        language_model = LanguageModelResponse(
                            id=language_id,
                            code=lang_result.data.code,
                            title=lang_result.data.name,
                            alt_title=lang_result.data.alt_name,
                        )

            else:
                # New user, perform signup
                signup_result = await self._oauth_service.signup_async(
                    provider=AuthProvider.GOOGLE,
                    provider_key=google_user_id,
                    name=google_user_name,
                    email_id=verify_result.get("email"),
                    email_verified=verify_result.get("email_verified", False),
                    check_provider=False,
                )
                if not signup_result.succeeded or signup_result.data is None:
                    return GenericResult.fail(signup_result.messages)

                login_id, user_id = (
                    signup_result.data.login_id,
                    signup_result.data.user_id,
                )
                self._mixpanel.track(
                    MixpanelEvents.SIGNUP_INITIALIZED,
                    {
                        "provider": AuthProvider.GOOGLE.name,
                        "provider_key": google_user_id,
                        "email": verify_result.get("email"),
                        "login_id": login_id,
                        "user_id": user_id,
                        "name": google_user_name,
                    },
                )

                self._mixpanel.identify(user_id)

            # Perform login
            login_result = await self._oauth_service.login_async(login_id, user_id)  # type: ignore
            if not login_result.succeeded or login_result.data is None:
                return GenericResult.fail(login_result.messages)

            # Return success response
            return GenericResult(
                succeeded=True,
                data=GoogleOAuthResponse(
                    token=login_result.data.token,
                    token_expired_at=login_result.data.token_expired_at,
                    refresh_token=login_result.data.refresh_token,
                    refresh_token_expired_at=login_result.data.refresh_token_expired_at,
                    name=google_user_name,
                    login_id=login_id,  # type: ignore
                    user_id=user_id,  # type: ignore
                    is_signup=is_signup,
                    is_language_selected=is_language_selected,
                    language=language_model,
                ),
            )

        except GoogleAuthError as auth_error:
            return GenericResult.fail(
                [
                    "Google authentication failed. Please try again or contact support if the problem persists.",
                    str(auth_error),
                ]
            )

        except Exception as exc:
            _LOGGER.exception("An error occurred during authentication.")
            return GenericResult.fail(
                [
                    "An error occurred during authentication. Please try again later.",
                    str(exc),
                ]
            )


class RefreshTokenCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        oauth_service: IOAuthService,
        authtoken_repo: Repository[AuthToken],
    ) -> None:
        self._oauth_service = oauth_service
        self._authtoken_repo = authtoken_repo

    async def handle(
        self, command: RefreshTokenCommand
    ) -> GenericResult[TokenResponse]:
        """
        Handles refreshing the OAuth token.

        Args:
          command (RefreshTokenCommand): The command containing the current token.

        Returns:
          GenericResult[TokenResponse]: The result with the new token details or an error message.
        """
        try:
            # Decode the JWT token without verifying expiration
            is_valid_token, token_payload = self._oauth_service.decode_jwt_token(
                token=command.token, verify_exp=False
            )

            if not is_valid_token or not isinstance(token_payload, JwtPayload):
                return GenericResult.fail(
                    [
                        "JWT token validation failed. Ensure the token is correct and valid.",
                        str(token_payload),
                    ]
                )

            # Fetch the auth token from the repository
            authtoken = await self._authtoken_repo.get_by_id_async(
                token_payload.token_id, False
            )
            if not authtoken or not authtoken.is_active:
                return GenericResult.fail(
                    ["Invalid token. No matching token found in the system."]
                )

            # Validate the user associated with the token
            if authtoken.user_id != token_payload.user_id:
                return GenericResult.fail(
                    ["Invalid token. The user does not match. Please log in again."]
                )

            # Check token status and expiration
            datetime_now = datetime.now(timezone.utc)
            if datetime_now > authtoken.refresh_token_expired_at:
                return GenericResult.fail(
                    ["Your token is either inactive or expired. Please log in again."]
                )

            await self._authtoken_repo.get_async_collection().update_one(
                {AuthToken.Fields.ID: authtoken.id},
                {
                    "$set": {
                        AuthToken.Fields.MODIFIED_AT: datetime_now,
                        AuthToken.Fields.IS_ACTIVE: False,
                    }
                },
            )

            token_result = await self._oauth_service.create_authtoken_async(
                user_id=token_payload.user_id,
                login_id=authtoken.login_id,
                parent_id=authtoken.id,
            )
            if not token_result.succeeded or not token_result.data:
                return GenericResult.fail(token_result.messages)

            authtoken, token = token_result.data

            # Return the updated token response
            return GenericResult(
                succeeded=True,
                data=TokenResponse(
                    token=token,
                    token_expired_at=authtoken.token_expired_at,
                    refresh_token=authtoken.refresh_token,
                    refresh_token_expired_at=authtoken.refresh_token_expired_at,
                ),
            )

        except Exception as e:
            return GenericResult.fail(
                [
                    "An error occurred while refreshing the token. Please try again later.",
                    str(e),
                ]
            )
