from ....schemas.queries import CacheableFilter


class ConfigurationQuery(CacheableFilter):
    """
    Represent the configuration query with caching filter.
    """

    __cache_key__ = f"OAuth{__qualname__}"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60
