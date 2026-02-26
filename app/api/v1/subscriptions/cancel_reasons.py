from typing import List, Optional
from logging import getLogger
from fastapi import HTTPException
from pydantic import Field
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from ....core.base import UniqueId, BaseQueryHandler
from ....core.cache import ICacheStore
from ....schemas.queries import BaseQuery, CacheableModel
from ....data.repository import Repository
from ....data.models.subscription import Subscription
from ....data.models.product import ProductExtendedAttribute, CancelReason


_LOGGER = getLogger(__name__)


class CancelReasonQuery(BaseQuery, CacheableModel):
    """Cacheable filter for querying subscription cancel reasons."""

    __cache_key__ = f"{Subscription.__name__}:cancelreasons"

    product_id: Optional[UniqueId] = Field(
        ..., alias="productId", description="Filter by Product ID"
    )

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60


class CancelReasonQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        product_attr_repo: Repository[ProductExtendedAttribute],
    ) -> None:
        self._cache_store = cache_store
        self._product_attr_repo = product_attr_repo

    async def handle(self, query: CancelReasonQuery) -> List[str]:
        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    return response

            cursor = self._product_attr_repo.get_async_collection().find(
                {
                    ProductExtendedAttribute.F.KEY: ProductExtendedAttribute.Keys.SUBSCRIPTION_CANCEL_REASON,
                    ProductExtendedAttribute.F.ENTITY_ID: query.product_id,
                    ProductExtendedAttribute.F.IS_ACTIVE: True,
                },
                {
                    ProductExtendedAttribute.F.ID: 1,
                    ProductExtendedAttribute.F.KEYVALUE: 1,
                },
            )

            if not (entities := await cursor.to_list(None)):
                return []

            reasons: List[CancelReason] = [
                CancelReason(**key_value)
                for x in entities
                if (key_value := x.get(ProductExtendedAttribute.F.KEYVALUE))
            ]
            reasons.sort(
                key=lambda x: x.sort_order if x.sort_order != 0 else float("inf")
            )
            response = [reason.reason for reason in reasons]
            await self._cache_store.set_async(cache_key, response)

            return response

        except Exception as e:
            _LOGGER.exception(f"Error while processing CancelReasonsQuery: {e}")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An error occurred while processing the request.",
            )
