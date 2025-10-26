from datetime import timedelta, timezone
from ....core.utils import datetime_now, DEFAULT_OFFSET
from ....schemas.queries import CacheableFilter


class ConfigurationQuery(CacheableFilter):
    """
    Represent the configuration query with caching filter.
    """
    
    __cache_key__ = f"App{__qualname__}"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        now = datetime_now(timezone(DEFAULT_OFFSET))
        next_day_start = (now + timedelta(days=1)).replace(
            hour=0, minute=0, second=1, microsecond=0
        )
        self.cache_ttl = int((next_day_start - now).total_seconds())
