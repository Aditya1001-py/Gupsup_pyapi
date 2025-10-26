from typing import List, Optional
from pydantic import Field
from ....schemas.queries import CacheableFilter
from ....models.poster import PosterTemplate
from ....core.base import UniqueId


class TemplateListQuery(CacheableFilter):
    """
    Query for fetching template list with caching support.
    """

    __cache_key__ = f"{PosterTemplate.__name__}:list:"

    ids: Optional[List[UniqueId]] = Field(
        default=None, description="List of template IDs."
    )

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60
