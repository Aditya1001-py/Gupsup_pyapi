from pydantic import Field, PrivateAttr
from typing import Any, Dict, List, Optional
from pymongo import ASCENDING

from ....db.repository import Repository
from ....core.logging import get_logger
from ....core.base import UniqueId, BaseQueryHandler
from ....core.cache import ICacheStore, ICacheKeyService
from ....models.language import Language
from ....schemas.responses import BaseResponse
from ....schemas.queries import BaseQuery, CacheableModel


_LOGGER = get_logger(__name__)


class ItemProjection(BaseQuery):
    alt_name: bool = Field(
        default=True, description="Include language alternative title in the response"
    )
    icon_text: bool = Field(
        default=True, description="Include language icon or text representation"
    )
    is_active: bool = Field(default=True, description="Include active/inactive status")


class ListQuery(BaseQuery, CacheableModel):
    __cache_key__ = f"{Language.__name__}:admin:{__qualname__}"
    _projection: Optional[ItemProjection] = PrivateAttr(default=None)

    ids: Optional[List[UniqueId]] = Field(
        default=None, description="Filter by a list of language IDs"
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
            '\'{"alt_name": true, "icon_text": false}\''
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

        # 🔑 normalize `project` if it was a JSON string or dict
        if isinstance(self.project, str):
            self._projection = ItemProjection.model_validate_json(self.project)
        elif isinstance(self.project, dict):
            self._projection = ItemProjection.model_validate(self.project)

        self.add_cache_prefix(f"{Language.__name__}:", f"{Language.__name__}:admin:")
        self.cache_ttl = 24 * 60 * 60  # 1 day


class ListItem(BaseResponse):
    id: str = Field(..., description="Unique identifier of the language")
    name: str = Field(default=None, description="Name of the language")
    alt_name: Optional[str] = Field(default=None, description="Alternative name")
    icon_text: Optional[str] = Field(
        default=None, description="Icon or text representing the language"
    )
    is_active: Optional[bool] = Field(
        default=None, description="Whether the language is active"
    )


class ListQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        cache_key_service: ICacheKeyService,
        lang_repo: Repository[Language],
    ) -> None:
        self._cache_store = cache_store
        self._cache_key_service = cache_key_service
        self._lang_repo = lang_repo

    async def handle(self, query: ListQuery) -> List[ListItem]:
        try:
            _LOGGER.debug("Starting ListQuery handling for languages. Query: %s", query)

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                cache_items = await self._cache_store.get_async(cache_key)
                if cache_items:
                    _LOGGER.debug("Languages fetched from cache. Key: %s", cache_key)
                    return cache_items

            # Build projection dynamically
            projection: Dict[str, int] = {
                Language.Fields.ID: 1,
                Language.Fields.NAME: 1,
            }
            if query.projection.alt_name:
                projection[Language.Fields.ALT_NAME] = 1
            if query.projection.is_active:
                projection[Language.Fields.IS_ACTIVE] = 1
            if query.projection.icon_text:
                projection[Language.Fields.ICON_TEXT] = 1

            # Build filters
            filters: Dict[str, Any] = {Language.Fields.DELETED: False}
            if query.ids:
                filters[Language.Fields.ID] = {"$in": query.ids}

            _LOGGER.debug(
                "Fetching languages from DB. Filters: %s, Projection: %s",
                filters,
                projection,
            )

            cursor = (
                self._lang_repo.get_async_collection()
                .find(filters, projection)
                .sort([(Language.Fields.SORTING_ORDER, ASCENDING)])
            )

            if query.skip:
                cursor = cursor.skip(query.skip)
            if query.limit:
                cursor = cursor.limit(query.limit)

            items: List[ListItem] = []
            async for entity in cursor:
                model = ListItem(
                    id=str(entity.get(Language.Fields.ID)),
                    name=entity.get(Language.Fields.NAME),
                )
                if query.projection.alt_name:
                    model.alt_name = entity.get(Language.Fields.ALT_NAME)
                if query.projection.is_active:
                    model.is_active = entity.get(Language.Fields.IS_ACTIVE)
                if query.projection.icon_text:
                    model.icon_text = entity.get(Language.Fields.ICON_TEXT)
                items.append(model)

            await self._cache_store.set_async(cache_key, items)
            _LOGGER.debug(
                "Languages fetched from DB and cached. Key: %s, Count: %d",
                cache_key,
                len(items),
            )

            return items

        except Exception as exc:
            _LOGGER.exception("Error while handling ListQuery for languages: %s", exc)
            raise
