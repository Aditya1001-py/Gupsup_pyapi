from pydantic import Field, Json, PrivateAttr
from typing import Any, Dict, List, Optional
from pymongo import ASCENDING

from ....db.repository import Repository
from ....core.logging import get_logger
from ....core.base import UniqueId, BaseQueryHandler
from ....core.cache import ICacheStore, ICacheKeyService
from ....models.category import Category
from ....schemas.responses import BaseResponse
from ....schemas.queries import BaseQuery, CacheableModel

_LOGGER = get_logger(__name__)


class ItemProjection(BaseQuery):
    title: bool = Field(
        default=True, description="Include category title in the response"
    )
    is_active: bool = Field(
        default=True, alias="isActive", description="Include active/inactive status"
    )


class ListQuery(BaseQuery, CacheableModel):
    __cache_key__ = f"{Category.__name__}:admin:{__qualname__}"
    _projection: Optional[ItemProjection] = PrivateAttr(default=None)

    ids: Optional[List[UniqueId]] = Field(
        default=None, description="Filter by a list of category IDs"
    )
    skip: Optional[int] = Field(
        default=None, description="Number of records to skip (for pagination)"
    )
    limit: Optional[int] = Field(
        default=None, description="Maximum number of records to return (for pagination)"
    )
    project: Optional[str] = Field(
        default=None,
        description=(
            "JSON defining which fields to include, e.g. "
            '\'{"title": true, "isActive": false}\''
        ),
    )

    @property
    def projection(self) -> ItemProjection:
        if self._projection:
            return self._projection

        self._projection = ItemProjection()
        return self._projection

    def model_post_init(self, __context):
        super().model_post_init(__context)

        # 🔑 normalize `project` if it was a JSON string
        if isinstance(self.project, str):
            self._projection = ItemProjection.model_validate_json(self.project)
        elif isinstance(self.project, dict):
            self._projection = ItemProjection.model_validate(self.project)

        self.add_cache_prefix(f"{Category.__name__}:", f"{Category.__name__}:admin:")
        self.cache_ttl = 24 * 60 * 60  # 1 day


class ListItem(BaseResponse):
    id: str = Field(..., description="Unique identifier of the category")
    title: Optional[str] = Field(default=None, description="Name of the category")
    is_active: Optional[bool] = Field(
        default=None, description="Whether the category is active"
    )


class ListQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        cache_key_service: ICacheKeyService,
        category_repo: Repository[Category],
    ) -> None:
        self._cache_store = cache_store
        self._cache_key_service = cache_key_service
        self._category_repo = category_repo

    async def handle(self, query: ListQuery) -> List[ListItem]:
        try:
            _LOGGER.debug(
                "Starting ListQuery handling for categories. Query: %s", query
            )

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                cache_items = await self._cache_store.get_async(cache_key)
                if cache_items:
                    _LOGGER.info("Categories fetched from cache. Key: %s", cache_key)
                    return cache_items

            # Build projection dynamically
            projection: Dict[str, int] = {Category.Fields.ID: 1}
            if query.projection.title:
                projection[Category.Fields.TITLE] = 1
            if query.projection.is_active:
                projection[Category.Fields.IS_ACTIVE] = 1

            # Build filters
            filters: Dict[str, Any] = {Category.Fields.DELETED: False}
            if query.ids:
                filters[Category.Fields.ID] = {"$in": query.ids}

            _LOGGER.debug(
                "Fetching categories from DB. Filters: %s, Projection: %s",
                filters,
                projection,
            )

            cursor = (
                self._category_repo.get_async_collection()
                .find(filters, projection)
                .sort({Category.Fields.SORTING_ORDER: ASCENDING})
            )

            if query.skip:
                cursor = cursor.skip(query.skip)
            if query.limit:
                cursor = cursor.limit(query.limit)

            items: List[ListItem] = []
            async for entity in cursor:
                model = ListItem(id=str(entity.get(Category.Fields.ID)))
                if query.projection.title:
                    model.title = entity.get(Category.Fields.TITLE)
                if query.projection.is_active:
                    model.is_active = entity.get(Category.Fields.IS_ACTIVE)
                items.append(model)

            await self._cache_store.set_async(cache_key, items)
            _LOGGER.info(
                "Categories fetched from DB and cached. Key: %s, Count: %d",
                cache_key,
                len(items),
            )

            return items

        except Exception as exc:
            _LOGGER.exception("Error while handling ListQuery for categories: %s", exc)
            raise
