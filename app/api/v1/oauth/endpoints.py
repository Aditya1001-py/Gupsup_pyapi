from fastapi import APIRouter, Body, Depends, HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from ....schemas.responses import MediaTypes, ApiErrorResponses
from .queries_handler import (
    ConfigurationQuery,
    ConfigurationResponse,
    ConfigurationQueryHandler,
)
from .commands_handler import (
    GoogleOAuthCommand,
    GoogleOAuthResponse,
    GoogleOAuthCommandHandler,
    RefreshTokenCommand,
    TokenResponse,
    RefreshTokenCommandHandler,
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
    such as supported OAuth providers, registration flags, password policies, or client behavior
    toggles.

    Query Parameters:
      - Defined in `ConfigurationQuery`, such as platform type, version, or environment.

    Responses:
      - 200 OK: Configuration successfully retrieved.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.
    """

    handler = resolve(ConfigurationQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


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
    register a new account. It returns token data along with user profile details if successful.

    Request Body:
      - id_token (str): A valid OAuth ID token issued by Google.

    Responses:
      - 200 OK: Login or registration succeeded. Returns user and token information.
      - 400 Bad Request: Token was invalid or user creation failed.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 500 Internal Server Error: Authentication failed due to an internal error.
    """

    handler = resolve(GoogleOAuthCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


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

    This endpoint accepts a refresh token and returns a new access token (and optionally
    a new refresh token) if the provided token is still valid.

    Request Body:
      - token (str): The previous access token used for context.
      - refresh_token (str): The refresh token previously issued to the user.

    Responses:
      - 200 OK: New access (and refresh) token issued successfully.
      - 400 Bad Request: Provided refresh token is invalid or expired.
      - 422 Unprocessable Entity: Request body failed validation.
      - 500 Internal Server Error: Token refresh failed due to a server error.
    """
    handler = resolve(RefreshTokenCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
