from fastapi import APIRouter, Depends, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.base import UniqueId
from ....container import Container, get_container, resolve
from ....schemas.responses import ApiErrorResponses
from .subscription_plans import (
    SubscriptionPlansQuery,
    SubscriptionPlansQueryHandler,
    SubscriptionPlansResponse,
)
from .wallet_recharges import (
    WalletRechargesQuery,
    WalletRechargesQueryHandler,
    WalletRechargesResponse,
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
async def subscription_plans_async(
    id: UniqueId = Path(
        ...,
        description="Unique identifier of the product.",
    ),
    filters: SubscriptionPlansQuery = Depends(),
    container: Container = Depends(get_container),
) -> SubscriptionPlansResponse:
    """
    Retrieve authentication configuration settings.

    This endpoint provides configuration data required for login and registration flows,
    such as supported OAuth providers, registration flags, password policies, or client behavior
    toggles.

    Query Parameters:
        - Defined in `SubscriptionPlansQuery`, such as product ID, country ID, and filtering options.

    Responses:
        - 200 OK: Configuration successfully retrieved.
        - 400 Bad Request: Request was malformed or invalid.
        - 422 Unprocessable Entity: Validation failed for input parameters.
        - 500 Internal Server Error: Unexpected error occurred during processing.
    """

    filters.id = UniqueId(id)
    handler = resolve(SubscriptionPlansQueryHandler, container)
    return await handler.handle(filters)


@router.get(
    path="/wallet-recharges",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def wallet_recharges_async(
    filters: WalletRechargesQuery = Depends(),
    container: Container = Depends(get_container),
) -> WalletRechargesResponse:
    """
    Retrieve wallet recharge products with pricing and tax details.

    This endpoint provides a list of available wallet recharge products filtered by
    country. Each product includes coin amounts, pricing information with discounts,
    applicable taxes, and associated tags. The response is cached for improved
    performance and updated based on product availability.

    Query Parameters:
      - Defined in WalletRechargesQuery, including country_id, conversation_id,
        and optional bypass_cache flag.

    Responses:
      - 200 OK: Wallet recharge products successfully retrieved.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(WalletRechargesQueryHandler, container)
    return await handler.handle(filters)
