from ....schemas.queries import ByIdFilter, ByLanguageIdFilter
from ....models.countrystate import CountryState


class StatesQuery(ByLanguageIdFilter):
    """Cacheable filter for querying states."""

    __cache_key__ = f"{CountryState.__name__}:list"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60


class StateDistrictsQuery(ByIdFilter, ByLanguageIdFilter):
    """Cacheable filter for querying state districts."""

    __cache_key__ = f"{CountryState.__name__}:byid:{{0}}:districts"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60
        self.add_cache_prefix(f"{CountryState.__name__}:byid:{{0}}")


class StatePartiesQuery(ByIdFilter, ByLanguageIdFilter):
    """Cacheable filter for querying state parties."""

    __cache_key__ = f"{CountryState.__name__}:byid:{{0}}:parties"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60
        self.add_cache_prefix(f"{CountryState.__name__}:byid:{{0}}")
