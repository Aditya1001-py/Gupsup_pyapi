from typing import Optional
from pydantic import Field
from ....schemas.queries import ByLanguageIdFilter
from ....data.models.subscription import Subscription


class CancelReasonQuery(ByLanguageIdFilter):
    """Cacheable filter for querying subscription cancel reasons."""

    __cache_key__ = f"{Subscription.__name__}:cancelreasons"
    
    product_id: Optional[str] = Field(..., alias="productId", description="Filter by Product ID")

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60

