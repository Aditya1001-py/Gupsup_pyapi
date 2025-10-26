from pydantic import Field, PrivateAttr
from typing import Any, Dict, List, Optional
from pymongo import ASCENDING

from ....db.repository import Repository
from ....core.logging import get_logger
from ....core.base import UniqueId, BaseQueryHandler
from ....core.cache import ICacheStore, ICacheKeyService
from ....models.countrystate import CountryState
from ....schemas.responses import BaseResponse
from ....schemas.queries import BaseQuery, CacheableModel


_LOGGER = get_logger(__name__)


class ItemProjection(BaseQuery):
    code: bool = Field(
        default=True,
        description="Include state code (short identifier) in the response",
    )
    is_main: bool = Field(
        default=True, description="Whether this is a main/primary state"
    )
    is_active: bool = Field(
        default=True, description="Include active/inactive status of the state"
    )


class ListQuery(BaseQuery, CacheableModel):
    __cache_key__ = f"{CountryState.__name__}:admin:{__qualname__}"
    _projection: Optional[ItemProjection] = PrivateAttr(default=None)

    ids: Optional[List[UniqueId]] = Field(
        default=None, description="Filter by a list of state IDs"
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
            '\'{"code": true, "is_active": false}\''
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

        if isinstance(self.project, str):
            self._projection = ItemProjection.model_validate_json(self.project)
        elif isinstance(self.project, dict):
            self._projection = ItemProjection.model_validate(self.project)

        self.add_cache_prefix(
            f"{CountryState.__name__}:", f"{CountryState.__name__}:admin:"
        )
        self.cache_ttl = 24 * 60 * 60  # 1 day


class ListItem(BaseResponse):
    id: str = Field(..., description="Unique identifier of the state")
    name: str = Field(default=None, description="Full name of the state")
    code: Optional[str] = Field(default=None, description="Short code of the state")
    is_main: Optional[bool] = Field(
        default=None, description="Whether this is a main/primary state"
    )
    is_active: Optional[bool] = Field(
        default=None, description="Whether the state is active"
    )


class ListQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        cache_key_service: ICacheKeyService,
        state_repo: Repository[CountryState],
    ) -> None:
        self._cache_store = cache_store
        self._cache_key_service = cache_key_service
        self._state_repo = state_repo

    async def handle(self, query: ListQuery) -> List[ListItem]:
        try:
            _LOGGER.debug("Starting ListQuery handling for states. Query: %s", query)

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                cache_items = await self._cache_store.get_async(cache_key)
                if cache_items:
                    _LOGGER.debug("States fetched from cache. Key: %s", cache_key)
                    return cache_items

            # Build projection dynamically
            projection: Dict[str, int] = {
                CountryState.Fields.ID: 1,
                CountryState.Fields.NAME: 1,
            }
            if query.projection.code:
                projection[CountryState.Fields.ISO_CODE] = 1
            if query.projection.is_main:
                projection[CountryState.Fields.IS_MAIN] = 1
            if query.projection.is_active:
                projection[CountryState.Fields.IS_ACTIVE] = 1

            # Build filters
            filters: Dict[str, Any] = {CountryState.Fields.DELETED: False}
            if query.ids:
                filters[CountryState.Fields.ID] = {"$in": query.ids}

            _LOGGER.debug(
                "Fetching states from DB. Filters: %s, Projection: %s",
                filters,
                projection,
            )

            cursor = (
                self._state_repo.get_async_collection()
                .find(filters, projection)
                .sort([(CountryState.Fields.NAME, ASCENDING)])
            )

            if query.skip:
                cursor = cursor.skip(query.skip)
            if query.limit:
                cursor = cursor.limit(query.limit)

            items: List[ListItem] = []
            async for entity in cursor:
                model = ListItem(
                    id=str(entity.get(CountryState.Fields.ID)),
                    name=entity.get(CountryState.Fields.NAME),
                )
                if query.projection.code:
                    model.code = str(
                        entity.get(CountryState.Fields.ISO_CODE, "")
                    ).lstrip("IN-")
                if query.projection.is_main:
                    model.is_main = entity.get(CountryState.Fields.IS_MAIN)
                if query.projection.is_active:
                    model.is_active = entity.get(CountryState.Fields.IS_ACTIVE)

                items.append(model)

            await self._cache_store.set_async(cache_key, items)
            _LOGGER.debug(
                "States fetched from DB and cached. Key: %s, Count: %d",
                cache_key,
                len(items),
            )

            return items

        except Exception as exc:
            _LOGGER.exception("Error while handling ListQuery for states: %s", exc)
            raise
