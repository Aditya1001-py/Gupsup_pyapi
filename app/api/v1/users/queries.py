from ....schemas.queries import ByIdFilter, PaginatedFilter
from ....data.models.user import User


class UserMeQuery(ByIdFilter):
    """
    Represent the user me query with caching filter.
    """

    __cache_key__ = f"{User.__name__}:byid:{{0}}:me"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 1 * 60 * 60
        self.add_cache_prefix(f"{User.__name__}:byid:{{0}}")


class PaginatedProfilePhotosQuery(ByIdFilter, PaginatedFilter):
    """
    Represents a paginated filter for profile photos with caching.
    """

    __cache_key__ = f"{User.__name__}:byid:{{0}}:dps:"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 1 * 60 * 60
        self.add_cache_prefix(f"{User.__name__}:byid:{{0}}")


class PaginatedPostersQuery(PaginatedFilter, ByIdFilter):
    """
    Represents a paginated filter for profile photos with caching.
    """

    __cache_key__ = f"{User.__name__}:byid:{{0}}:posters:"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 1 * 60 * 60
        self.add_cache_prefix(f"{User.__name__}:byid:{{0}}")
