from fastapi import APIRouter, Depends
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from .balance import (
    WalletBalanceQuery,
    WalletBalanceResponse,
    WalletBalanceQueryHandler,
)
from ....container import Container, get_container, resolve, authorize
from ....schemas.responses import ApiErrorResponses

router = APIRouter(prefix="/wallets", tags=["Wallets"])


@router.get(
    path="/balance",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def get_balance_async(
    filters: WalletBalanceQuery = Depends(),
    container: Container = Depends(get_container),
) -> WalletBalanceResponse:
    """
    Retrieve wallet balance for the authenticated user.

    This endpoint provides the user's wallet monetary balance and coin balance.
    If the user does not have a wallet yet, both balances are returned as zero.
    The response is cached for improved performance.

    Query Parameters:
      - Defined in `WalletBalanceQuery`.

    Responses:
      - 200 OK: Wallet balance successfully retrieved.
      - 400 Bad Request: Request was malformed or invalid.
      - 401 Unauthorized: Authentication token is missing or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - Authorization is required to access this endpoint.
    """

    handler = resolve(WalletBalanceQueryHandler, container)
    return await handler.handle(filters)
