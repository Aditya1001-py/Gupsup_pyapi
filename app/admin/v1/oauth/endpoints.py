from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException
from starlette.status import (
    HTTP_423_LOCKED,
    HTTP_404_NOT_FOUND,
    HTTP_400_BAD_REQUEST,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_422_UNPROCESSABLE_CONTENT,
)
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from ....schemas.responses import MediaTypes, ApiErrorResponses
from .commands_handler import (
    VerifyPhoneCommand,
    VerifyPhoneResponse,
    VerifyPhoneCommandHandler,
    VerifyPhoneResendCommand,
    VerifyPhoneResendCommandHandler,
    VerifyPhoneSubmitCommand,
    SigninResponse,
    VerifyPhoneSubmitCommandHandler,
    RefreshTokenCommand,
    TokenResponse,
    RefreshTokenCommandHandler,
)

router = APIRouter(prefix="/oauth", tags=["OAuth"])


@router.post(
    path="/verify-phone",
    responses={
        HTTP_423_LOCKED: ApiErrorResponses.LOCKED,
        HTTP_404_NOT_FOUND: ApiErrorResponses.NOT_FOUND,
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def verify_phone_async(
    tasks: BackgroundTasks,
    container: Container = Depends(get_container),
    command: VerifyPhoneCommand = Body(..., media_type=MediaTypes.JSON),
) -> VerifyPhoneResponse:
    """
    Verify if the phone number is registered and trigger OTP for login.

    This endpoint checks whether a phone number exists in the system.
    If it is already registered, an OTP is sent to the number for login purposes.

    Request Body:
      - phoneNumber (str): The user's mobile number to verify.
      - dialcode (Optional[str]): Country dial code (e.g., "+91").

    Responses:
      - 200 OK: Phone number exists or verified successfully. OTP sent if applicable.
      - 400 Bad Request: Invalid phone number format or OTP trigger failed.
      - 404 Not Found: No user found with the provided phone number.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 423 Locked: Account temporarily locked due to multiple failed attempts.
      - 500 Internal Server Error: Verification failed due to a server-side issue.
    """

    handler = resolve(VerifyPhoneCommandHandler, container)
    handler.tasks = tasks
    return await handler.handle(command)


@router.post(
    path="/verify-phone-resend",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_429_TOO_MANY_REQUESTS: ApiErrorResponses.TOO_MANY_REQUESTS,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def verify_phone_resend_async(
    tasks: BackgroundTasks,
    container: Container = Depends(get_container),
    command: VerifyPhoneResendCommand = Body(..., media_type=MediaTypes.JSON),
) -> VerifyPhoneResponse:
    """
    Resend OTP to verify a registered phone number.

    This endpoint resends the OTP to the specified phone number if it already exists
    in the system. It is typically used when the previous OTP was not received or expired.

    Request Body:
      - phoneNumber (str): The user's mobile number to verify.
      - dialcode (Optional[str]): Country dial code (e.g., "+91").
      - requestId (str): Unique ID from the previous OTP request, used to track/resend OTP.

    Responses:
      - 200 OK: OTP resent successfully for the provided phone number.
      - 400 Bad Request: Invalid phone number or resend request failed.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 500 Internal Server Error: Resend operation failed due to a server error.
    """

    handler = resolve(VerifyPhoneResendCommandHandler, container)
    handler.tasks = tasks
    return await handler.handle(command)


@router.post(
    path="/verify-phone-submit",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def verify_phone_submit_async(
    container: Container = Depends(get_container),
    command: VerifyPhoneSubmitCommand = Body(..., media_type=MediaTypes.JSON),
) -> SigninResponse:
    """
    Verify OTP for a registered phone number.

    This endpoint verifies the OTP submitted by the user to complete phone number verification.
    It is typically used after the user has received the OTP via a previous request.

    Request Body:
      - otp (str): The OTP code sent to the user's phone.
      - requestId (str): Unique ID of the previous OTP request.
      - dialcode (Optional[str]): Country dial code (e.g., "+91").
      - phoneNumber (str): The user's mobile number.

    Responses:
      - 200 OK: OTP verified successfully. Returns access and refresh tokens.
      - 400 Bad Request: Invalid OTP, expired request, or no matching record.
      - 422 Unprocessable Entity: Validation failed for the request body.
      - 500 Internal Server Error: OTP verification failed due to a server error.
    """

    handler = resolve(VerifyPhoneSubmitCommandHandler, container)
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
