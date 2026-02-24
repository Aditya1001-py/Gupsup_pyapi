from typing import List
from fastapi import HTTPException
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR
from ....data.repository import Repository
from ....data.models.product import ProductExtendedAttribute, CancelReasonModel
from ....core.cache import ICacheStore
from ....core.base import BaseQueryHandler
from ....core.utils import json_to_type
from ....core.logging import get_logger
from .queries import CancelReasonQuery


_LOGGER = get_logger(__name__)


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
                    ProductExtendedAttribute.Fields.KEY: ProductExtendedAttribute.Keys.SUBSCRIPTION_CANCEL_REASON,
                    ProductExtendedAttribute.Fields.ENTITY_ID: query.product_id,
                    ProductExtendedAttribute.Fields.IS_ACTIVE: True,
                },
                {
                    ProductExtendedAttribute.Fields.ID: 1,
                    ProductExtendedAttribute.Fields.JSON_VAL: 1,
                },
            )

            if not (entities := await cursor.to_list(None)):
                return []

            reasons: List[CancelReasonModel] = [
                reason
                for x in entities
                if (json_val := x.get(ProductExtendedAttribute.Fields.JSON_VAL))
                and (reason := json_to_type(json_val, CancelReasonModel))
            ]
            reasons.sort(key=lambda x: x.order if x.order != 0 else float("inf"))
            response = [reason.reason for reason in reasons]
            await self._cache_store.set_async(cache_key, response)

            return response

        except Exception as e:
            _LOGGER.exception(f"Error while processing CancelReasonsQuery: {e}")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An error occurred while processing the request.",
            )
