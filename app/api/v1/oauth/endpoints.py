from fastapi import APIRouter, Body, Depends, BackgroundTasks
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_429_TOO_MANY_REQUESTS,
)

from ....container import Container, get_container, resolve, authorize
from ....schemas.responses import ApiErrorResponses, MediaTypes
from .configurations import (
    ConfigurationQuery,
    ConfigurationResponse,
    ConfigurationQueryHandler,
)
from .external_google import (
    GoogleOAuthCommand,
    GoogleOAuthResponse,
    GoogleOAuthCommandHandler,
)
from .token_refresh import (
    RefreshTokenCommand,
    TokenResponse,
    RefreshTokenCommandHandler,
)
from .phone_verify import (
    PhoneVerifyCommand,
    PhoneVerifyResponse,
    PhoneVerifyCommandHandler,
)
from .phone_verify_resend import (
    PhoneVerifyResendCommand,
    PhoneVerifyResendCommandHandler,
)
from .phone_verify_submit import (
    PhoneVerifySubmitCommand,
    PhoneVerifySubmitResponse,
    PhoneVerifySubmitCommandHandler,
)
from .create_profile import (
    CreateProfileCommand,
    CreateProfileResponse,
    CreateProfileCommandHandler,
)


router = APIRouter(prefix="/oauth", tags=["OAuth"])


@router.get(
    path="/configurations",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def configurations_async(
    filters: ConfigurationQuery = Depends(),
    container: Container = Depends(get_container),
) -> ConfigurationResponse:
    """
    Retrieve authentication configuration settings.

    This endpoint provides configuration data required for login and registration flows,
    including supported OAuth providers, registration flags, and client behavior settings.

    Query Parameters:
      - Defined in `ConfigurationQuery`, including platform type and version.

    Responses:
      - 200 OK: Configuration successfully retrieved.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(ConfigurationQueryHandler, container)
    return await handler.handle(filters)


@router.post(
    path="/external/google",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def google_oauth_async(
    container: Container = Depends(get_container),
    command: GoogleOAuthCommand = Body(..., media_type=MediaTypes.JSON),
) -> GoogleOAuthResponse:
    """
    Authenticate or register a user via Google OAuth.

    This endpoint verifies a Google OAuth token to authenticate an existing user or
    register a new account, returning authentication tokens and user profile details.

    Request Body:
      - Defined in `GoogleOAuthCommand`, including Google ID token.

    Responses:
      - 200 OK: Login or registration succeeded with user and token information.
      - 400 Bad Request: Token was invalid or user creation failed.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 500 Internal Server Error: Authentication failed due to an internal error.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(GoogleOAuthCommandHandler, container)
    return await handler.handle(command)


@router.post(
    path="/phone/verify",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def phone_verify_async(
    tasks: BackgroundTasks,
    container: Container = Depends(get_container),
    command: PhoneVerifyCommand = Body(..., media_type=MediaTypes.JSON),
) -> PhoneVerifyResponse:
    """
    Verify phone number and trigger OTP for login.

    This endpoint checks whether a phone number is registered in the system and sends
    an OTP to the number for authentication purposes if the number exists.

    Request Body:
      - Defined in `PhoneVerifyCommand`, including phone number and dial code.

    Responses:
      - 200 OK: Phone number verified and OTP sent successfully.
      - 400 Bad Request: Invalid phone number format or OTP trigger failed.
      - 404 Not Found: No user found with the provided phone number.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 423 Locked: Account temporarily locked due to multiple failed attempts.
      - 500 Internal Server Error: Verification failed due to a server error.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(PhoneVerifyCommandHandler, container)
    handler.tasks = tasks
    return await handler.handle(command)


@router.post(
    path="/phone/verify-resend",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_429_TOO_MANY_REQUESTS: ApiErrorResponses.TOO_MANY_REQUESTS,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def phone_verify_resend_async(
    tasks: BackgroundTasks,
    container: Container = Depends(get_container),
    command: PhoneVerifyResendCommand = Body(..., media_type=MediaTypes.JSON),
) -> PhoneVerifyResponse:
    """
    Resend OTP to a registered phone number.

    This endpoint resends the OTP to the specified phone number when the previous OTP
    was not received or has expired. Requires the request ID from the initial verification.

    Request Body:
      - Defined in `PhoneVerifyResendCommand`, including phone number, dial code, and request ID.

    Responses:
      - 200 OK: OTP resent successfully to the provided phone number.
      - 400 Bad Request: Invalid phone number or resend request failed.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 429 Too Many Requests: Too many resend attempts within time limit.
      - 500 Internal Server Error: Resend operation failed due to a server error.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(PhoneVerifyResendCommandHandler, container)
    handler.tasks = tasks
    return await handler.handle(command)


@router.post(
    path="/phone/verify-submit",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def phone_verify_submit_async(
    container: Container = Depends(get_container),
    command: PhoneVerifySubmitCommand = Body(..., media_type=MediaTypes.JSON),
) -> PhoneVerifySubmitResponse:
    """
    Verify OTP and complete phone number authentication.

    This endpoint validates the OTP submitted by the user and returns authentication
    tokens upon successful verification.

    Request Body:
      - Defined in `PhoneVerifySubmitCommand`, including OTP code, request ID, and phone details.

    Responses:
      - 200 OK: OTP verified successfully with access and refresh tokens returned.
      - 400 Bad Request: Invalid OTP, expired request, or no matching record.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 500 Internal Server Error: OTP verification failed due to a server error.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(PhoneVerifySubmitCommandHandler, container)
    return await handler.handle(command)


@router.post(
    path="/tokens/refresh",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def refresh_token_async(
    container: Container = Depends(get_container),
    command: RefreshTokenCommand = Body(..., media_type=MediaTypes.JSON),
) -> TokenResponse:
    """
    Refresh an access token using a valid refresh token.

    This endpoint accepts a refresh token and returns a new access token and optionally
    a new refresh token if the provided refresh token is still valid.

    Request Body:
      - Defined in `RefreshTokenCommand`, including previous access token and refresh token.

    Responses:
      - 200 OK: New access and refresh tokens issued successfully.
      - 400 Bad Request: Provided refresh token is invalid or expired.
      - 422 Unprocessable Entity: Request body failed validation.
      - 500 Internal Server Error: Token refresh failed due to a server error.

    Dependencies:
      - No authentication required for this endpoint.
    """
    handler = resolve(RefreshTokenCommandHandler, container)
    return await handler.handle(command)


@router.post(
    path="/create-profile",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def create_profile_async(
    command: CreateProfileCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> CreateProfileResponse:
    """
    Complete user profile after successful authentication.

    This endpoint updates additional user profile details including full name, gender,
    and preferred language after the user has successfully authenticated via phone or OAuth.

    Request Body:
      - Defined in `CreateProfileCommand`, including full name, gender, and language preference.

    Responses:
      - 200 OK: User profile completed successfully.
      - 400 Bad Request: Invalid request or user not found.
      - 422 Unprocessable Entity: Request body validation failed.
      - 500 Internal Server Error: Profile completion failed due to a server error.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    handler = resolve(CreateProfileCommandHandler, container)
    return await handler.handle(command)
