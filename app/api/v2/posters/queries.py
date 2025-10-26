from pydantic import Field
from typing import List, Optional
from ....schemas.queries import PaginatedByTokenFilter, ByLanguageIdFilter
from ....models.poster import Poster
from ....core.base import UniqueId


class PaginatedByTokenQuery(ByLanguageIdFilter, PaginatedByTokenFilter):
    """
    Represents a paginated query for posters, supporting filters
    by language, category, party, and state. Includes token-based
    pagination and sliding cache key generation.
    """

    __cache_key__ = f"{Poster.__name__}:paginated:"

    state_id: Optional[UniqueId] = Field(
        default=None, description="State ID to filter posters.", alias="stateId"
    )
    party_id: Optional[UniqueId] = Field(
        default=None, description="Party ID to filter posters.", alias="partyId"
    )
    category_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of category IDs to filter posters.",
        alias="categoryIds",
    )

    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)
        self.cache_ttl = 2 * 60 * 60
