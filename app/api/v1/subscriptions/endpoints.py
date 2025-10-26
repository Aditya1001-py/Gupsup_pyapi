from typing import List
from fastapi import APIRouter, Body, Depends, Path, Query
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.fastapi import get_container, authorize
from ....dependencies.container import resolve, Container
from ....schemas.responses import MessageResponse, MediaTypes, ApiErrorResponses
from .commands_handler import (
    CancelSubscriptionCommand,
    CancelSubscriptionCommandHandler,
)
from .queries_handler import (
    CancelReasonQuery,
    CancelReasonQueryHandler,
)


router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


@router.get(
    path="/cancelreasons",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def get_cancel_reasons_async(
    query: CancelReasonQuery = Query(...),
    container: Container = Depends(get_container),
) -> List[str]:
    """
    Retrieves a list of cancellation reasons for a specific product.

    This endpoint returns all cancellation reasons associated with the given product ID.
    It is typically used to present cancellation options to users attempting to cancel a subscription,
    order, or service.

    Responses:
      - 200: Successfully returns the list of cancellation reasons.
      - 400: Failed to retrieve cancellation reasons due to invalid request or processing errors.
      - 422: Validation failed for one or more query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Query parameters are used to filter and identify the target product.
    """
    handler = resolve(CancelReasonQueryHandler, container)
    return await handler.handle(query)


@router.post(
    path="/{id}/cancel",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def cancel_async(
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="Unique identifier for the subscription to be canceled",
    ),
    command: CancelSubscriptionCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> MessageResponse:
    """
    Cancels a subscription by its unique identifier.

    This endpoint cancels an existing subscription using the provided subscription ID and
    cancellation details supplied in the request body.

    Responses:
      - 200: Subscription was successfully canceled.
      - 400: Failed to cancel the subscription due to invalid request or processing errors.
      - 422: Validation failed for one or more input parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Requires authorization to access this endpoint.
      - Path parameter `id` must be a 24-character subscription identifier.
      - Request body must contain the necessary cancellation details.
    """
    command.id = id
    handler = resolve(CancelSubscriptionCommandHandler, container)
    return await handler.handle(command)
