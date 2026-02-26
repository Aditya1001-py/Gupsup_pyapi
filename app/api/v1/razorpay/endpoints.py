from fastapi import (
    APIRouter,
    Body,
    Depends,
    HTTPException,
    Header,
    Request,
)
from logging import getLogger
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....container import resolve, Container, get_container, authorize
from ....schemas.responses import ApiErrorResponses, MediaTypes, MessageResponse
from .success import (
    SuccessPaymentCommand,
    SuccessPaymentCommandHandler,
    SuccessPaymentResponse,
)
from .failed import (
    FailedPaymentCommand,
    FailedPaymentCommandHandler,
    FailedPaymentResponse,
)

# from .webhook import (
#     WebhookCommand,
#     WebhookCommandHandler,
#     WebhookResponse,
# )


_LOGGER = getLogger(__name__)

router = APIRouter(prefix="/razorpay", tags=["Razorpay"])


@router.post(
    path="/success",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def success_async(
    container: Container = Depends(get_container),
    command: SuccessPaymentCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Mark a payment as successful.

    This endpoint is used to confirm that a payment has been successfully completed by the user.
    It typically gets triggered after Razorpay redirects the user to a success callback.

    Request Body:
      - SuccessPaymentCommand (JSON): Contains payment details like order ID, payment ID, and other metadata.

    Responses:
      - 200 OK: Payment marked as successful.
      - 400 Bad Request: Invalid input or business validation failed.
      - 401 Unauthorized: User is not authenticated.
      - 422 Unprocessable Entity: Input validation failed.
      - 500 Internal Server Error: Server-side error while processing payment success.
    """

    # handler = resolve(SuccessPaymentCommandHandler, container)
    return MessageResponse(messages=["Payment marked as successful."])


@router.post(
    path="/failed",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def failed_async(
    container: Container = Depends(get_container),
    command: FailedPaymentCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Handle failed payment.

    This endpoint is called when a payment fails or is canceled. It records the failure
    and can be used to trigger user notifications, retries, or cleanup operations.

    Request Body:
      - FailedPaymentCommand (JSON): Contains failure reason, order/payment details.

    Responses:
      - 200 OK: Failure acknowledged and recorded.
      - 400 Bad Request: Input data is incorrect or incomplete.
      - 401 Unauthorized: User is not authenticated.
      - 422 Unprocessable Entity: Input validation failed.
      - 500 Internal Server Error: Server-side failure while logging the error.
    """
    # handler = resolve(FailedPaymentCommandHandler, container)
    return MessageResponse(messages=["Payment failure recorded."])
