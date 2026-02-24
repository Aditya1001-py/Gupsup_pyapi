from ....schemas.queries import CacheableFilter
from ....data.models.language import Language


class LanguagesQuery(CacheableFilter):
    """
    Cacheable filter for querying category list by language and type.
    """

    __cache_key__ = f"{Language.__name__}:list"

    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)
        self.cache_ttl = 60 * 60 * 24  # 1 Day
