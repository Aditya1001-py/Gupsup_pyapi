from typing import Optional, Self
from pydantic import Field, PrivateAttr, model_validator

from ....core.base import UniqueId
from ....schemas.queries import ByIdFilter
from ....data.models.product import Product
#from ....data.models.poster import PosterType
from ....core.utils import parse_enum


class SubscriptionPlansQuery(ByIdFilter):
    """
    Query for fetching template list with caching support.
    """

    __cache_key__ = f"{Product.__name__}:byid:{{0}}:plans:"

    country_id: UniqueId = Field(
        default=UniqueId("64d6c9118312cbbe140a8daf"),
        description="Unique identifier for the country.",
    )
    poster_type_id: int = Field(
        default=100, description="Numeric ID representing the type of poster."
    )

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 60 * 60


