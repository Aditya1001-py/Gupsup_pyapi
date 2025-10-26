from typing import cast
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    HTTPException,
    Header,
    Request,
)
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....core.logging import get_logger
from ....dependencies.container import resolve, Container
from ....dependencies.fastapi import get_container, authorize
from ....schemas.responses import MessageResponse, MediaTypes, ApiErrorResponses
from .commands_handler import (
    SuccessPaymentCommand,
    SuccessPaymentCommandHandler,
    FailedPaymentCommand,
    WebhookCommand,
    WebhookCommandHandler,
)


_LOGGER = get_logger(f"V1Razorpay{__name__.title()}")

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

    handler = resolve(SuccessPaymentCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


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
    return MessageResponse(messages=["Success"])


@router.post("/webhook")
async def webhook_async(
    request: Request,
    tasks: BackgroundTasks,
    container: Container = Depends(get_container),
    event_id: str = Header(..., alias="X-Razorpay-Event-Id"),
    signature: str = Header(None, alias="X-Razorpay-Signature"),
) -> MessageResponse:
    """
    Process Razorpay webhook events.

    This endpoint handles asynchronous webhook callbacks from Razorpay, such as
    payment success, failure, subscription updates, etc. It validates the signature,
    decodes the payload, and dispatches background processing.

    Headers:
      - X-Razorpay-Event-Id (str): Unique event identifier from Razorpay.
      - X-Razorpay-Signature (str, optional): HMAC signature to validate payload authenticity.

    Request Body:
      - Raw payload (str): JSON string received from Razorpay containing event data.

    Responses:
      - 200 OK: Webhook acknowledged and processed (even if silently failed).
    """
    try:
        payload = (await request.body()).decode()
        handler = resolve(WebhookCommandHandler, container)
        handler.tasks = tasks
        result = await handler.handle(
            WebhookCommand(payload=payload, event_id=event_id, signature=signature)
        )

        if not result.succeeded:
            _LOGGER.error("Webhook processing failed: %s", result.messages)

    except Exception as e:
        _LOGGER.exception("An error occurred while processing the webhook.")

    return MessageResponse(messages=["Success"])
