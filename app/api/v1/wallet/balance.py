from logging import getLogger
from fastapi import HTTPException
from pydantic import Field
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR, HTTP_404_NOT_FOUND

from ....core.base import BaseQueryHandler
from ....core.cache import ICacheStore
from ....data.models.wallet import Wallet
from ....data.repository import Repository
from ....schemas.base import CacheableModel
from ....schemas.context import UserContext
from ....schemas.queries import BaseQuery
from ....schemas.responses import BaseResponse

_LOGGER = getLogger(__name__)


class WalletBalanceQuery(BaseQuery, CacheableModel):
    """Query for fetching wallet balance with caching support."""

    __cache_key__ = f"{Wallet.__name__}:balance:{{0}}"

    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)
        self.cache_ttl = 600  # Cache for 10 minutes


class WalletBalanceResponse(BaseResponse):
    """ " Response model for fetching wallet balance and coin balance."""

    balance: int = Field(
        default=0,
        description="Current balance of user in smallest currency unit.",
    )
    total_earning_amount: int = Field(
        default=0,
        description="Total earning amount of user in smallest currency unit.",
    )
    coin_balance: int = Field(
        default=0,
        description="Current coin balance of user.",
    )


class WalletBalanceQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        user_ctx: UserContext,
        cache_store: ICacheStore,
        wallet_repo: Repository[Wallet],
    ) -> None:

        self._user_ctx = user_ctx
        self._cache_store = cache_store
        self._wallet_repo = wallet_repo

    async def handle(self, query: WalletBalanceQuery) -> WalletBalanceResponse:
        """
        Handle the WalletBalanceQuery to fetch user's wallet balance.
        """
        _LOGGER.info("Handling WalletBalanceQuery: %s", query)

        try:
            query.add_cache_args(self._user_ctx.id, index=0)
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug(
                        "Cache hit for WalletBalanceQuery with key %s", cache_key
                    )
                    return response

            _LOGGER.debug("Cache miss for WalletBalanceQuery with key %s", cache_key)

            wallet = await self._wallet_repo.get_async_collection().find_one(
                {
                    Wallet.F.USER_ID: self._user_ctx.id,
                    Wallet.F.DELETED: False,
                },
                {
                    Wallet.F.ID: 1,
                    Wallet.F.BALANCE: 1,
                    Wallet.F.COIN_BALANCE: 1,
                    Wallet.F.TOTAL_EARNING_AMOUNT: 1,
                },
            )

            if not wallet:
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail=["Wallet not found for the user."],
                )

            response = WalletBalanceResponse(
                balance=wallet[Wallet.F.BALANCE],
                coin_balance=wallet[Wallet.F.COIN_BALANCE],
                total_earning_amount=wallet[Wallet.F.TOTAL_EARNING_AMOUNT],
            )

            await self._cache_store.set_async(cache_key, response)
            _LOGGER.debug("WalletBalanceQuery handled successfully.")
            return response

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception("Error occurred while handling WalletBalanceQuery")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An error occurred while fetching wallet balance. Please try again later.",
                    str(exc),
                ],
            )
