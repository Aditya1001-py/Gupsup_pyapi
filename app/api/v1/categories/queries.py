from typing import Optional
from pydantic import Field, model_validator
from datetime import timedelta, timezone
from fastapi import HTTPException
from starlette.status import HTTP_422_UNPROCESSABLE_CONTENT
from ....core.base import UniqueId
from ....core.utils import DEFAULT_OFFSET, datetime_now
from ....schemas.queries import ByLanguageIdFilter
from ....models.category import Category


class CategoriesQuery(ByLanguageIdFilter):
    """
    Cacheable filter for querying category list by language and type.
    """
    __cache_key__ = f"{Category.__name__}:list:"

    type_id: Optional[UniqueId] = Field(
        default=None,
        alias="typeId",
        description="Identifier of the category type for filtering.",
    )
    
    state_id: Optional[UniqueId] = Field(
        default=None,
        alias="stateId",
        description="Optional state identifier for additional filtering.",
    )
    
    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)
        if not self.type_id and not self.state_id:
            raise HTTPException(
                status_code=HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Either 'typeId' or 'stateId' must be provided.",
            )
        
        now = datetime_now(timezone(DEFAULT_OFFSET))
        next_day_start = (now + timedelta(days=1)).replace(
            hour=0, minute=0, second=1, microsecond=0
        )
        self.cache_ttl = int((next_day_start - now).total_seconds())

