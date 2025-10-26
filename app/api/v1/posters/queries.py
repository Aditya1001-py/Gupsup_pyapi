from pydantic import Field
from typing import List, Optional
from ....schemas.queries import (
    PaginatedFilter,
    ByLanguageIdFilter,
)
from ....models.poster import Poster
from ....core.base import UniqueId


class PaginatedQuery(ByLanguageIdFilter, PaginatedFilter):
    """
    Represent the user me query with caching filter.
    """
    
    __cache_key__ = f"{Poster.__name__}:paginatedv1:"

    state_id: Optional[UniqueId] = Field(default=None, alias="stateId")
    party_id: Optional[UniqueId] = Field(default=None, alias="partyId")
    category_ids: Optional[List[UniqueId]] = Field(default=None, alias="categoryIds")

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60

