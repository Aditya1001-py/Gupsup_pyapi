from fastapi import APIRouter, Depends, HTTPException, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from .queries_handler import (
    SubscriptionPlansQuery,
    SubscriptionPlanResponse,
    SubscriptionPlansQueryHandler,
)

router = APIRouter(prefix="/products", tags=["Products"])


@router.get(
    path="/{id}/plans",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def get_subscription_plans_async(
    filters: SubscriptionPlansQuery = Depends(),
    container: Container = Depends(get_container),
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="Unique identifier of the item to be retrieved.",
    ),
) -> SubscriptionPlanResponse:
    """
    Retrieve subscription plans for a given product ID.

    This endpoint fetches a list of available subscription plans for a specific product or item.
    The response is determined by provided query parameters such as `country_id` and `poster_type_id`.

    Path Parameters:
      - id (str): Unique identifier of the product (must be 24 characters long).

    Query Parameters:
      - countryId (str, optional): ID of the country to filter plans. Defaults to '64d6c9118312cbbe140a8daf'.
      - posterTypeId (int, optional): Numeric ID representing the poster type (e.g., 100 for NORMAL, 200 for PREMIUM).
      - bypassCache (bool, optional): If true, bypasses the cache and returns fresh data.
      - stateId (str, optional): Used for tenant- or region-specific filtering.

    Responses:
      - 200 OK: Subscription plans fetched successfully.
      - 400 Bad Request: Invalid ID or query parameters.
      - 422 Unprocessable Entity: Validation error in the query fields.
      - 500 Internal Server Error: Unexpected server error.
    """
    filters.id = id
    handler = resolve(SubscriptionPlansQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
