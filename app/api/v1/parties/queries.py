from pydantic import Field
from ....schemas.queries import ByIdFilter
from ....models.politicalparty import PoliticalParty
from ....core.base import UniqueId


class GetByIdQuery(ByIdFilter):
    """
    Query for fetching template list with caching support.
    """

    __cache_key__ = f"{PoliticalParty.__name__}.byid:{{0}}:"

    state_id: UniqueId = Field(
        ...,
        description="The unique identifier of the state to which the political party belongs.",
    )

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60
