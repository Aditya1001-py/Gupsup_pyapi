from pydantic import Field, PrivateAttr
from typing import Any, Dict, List, Optional
from pymongo import ASCENDING

from ....db.repository import Repository
from ....core.logging import get_logger
from ....core.base import UniqueId, BaseQueryHandler
from ....core.cache import ICacheStore, ICacheKeyService
from ....models.politicalparty import PoliticalParty
from ....models.countrystate import CountryStateParty
from ....schemas.responses import BaseResponse
from ....schemas.queries import BaseQuery, CacheableModel


_LOGGER = get_logger(__name__)


class ItemProjection(BaseQuery):
    short_name: bool = Field(
        default=True, description="Include political party short name in the response"
    )
    logo_url: bool = Field(default=True, description="Include political party logo URL")
    state_ids: bool = Field(
        default=True, description="Include list of associated state IDs"
    )
    is_active: bool = Field(
        default=True, description="Include active/inactive status of the party"
    )


class ListQuery(BaseQuery, CacheableModel):
    __cache_key__ = f"{PoliticalParty.__name__}:admin:{__qualname__}"
    _projection: Optional[ItemProjection] = PrivateAttr(default=None)

    ids: Optional[List[UniqueId]] = Field(
        default=None, description="Filter by a list of political party IDs"
    )
    skip_empty_states: Optional[bool] = Field(
        default=True, description="If true, items with empty stateId will be skipped."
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
            '\'{"short_name": true, "logo_url": false}\''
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

        self.add_cache_prefix(
            f"{PoliticalParty.__name__}:", f"{PoliticalParty.__name__}:admin:"
        )
        self.cache_ttl = 24 * 60 * 60  # 1 day


class ListItem(BaseResponse):
    id: str = Field(..., description="Unique identifier of the political party")
    name: str = Field(default=None, description="Full name of the political party")
    short_name: Optional[str] = Field(
        default=None, description="Short name of the political party"
    )
    logo_url: Optional[str] = Field(
        default=None, description="Logo URL of the political party"
    )
    state_ids: Optional[List[str]] = Field(
        default=None,
        description="List of state IDs associated with this political party",
    )
    is_active: Optional[bool] = Field(
        default=None, description="Whether the political party is active"
    )


class ListQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        cache_key_service: ICacheKeyService,
        party_repo: Repository[PoliticalParty],
    ) -> None:
        self._cache_store = cache_store
        self._cache_key_service = cache_key_service
        self._party_repo = party_repo

    async def handle(self, query: ListQuery) -> List[ListItem]:
        try:
            _LOGGER.debug("Starting ListQuery handling for parties. Query: %s", query)

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                cache_items = await self._cache_store.get_async(cache_key)
                if cache_items:
                    _LOGGER.debug("Parties fetched from cache. Key: %s", cache_key)
                    return cache_items

            # Build projection dynamically
            projection: Dict[str, int] = {
                PoliticalParty.Fields.ID: 1,
                PoliticalParty.Fields.NAME: 1,
            }
            if query.projection.short_name:
                projection[PoliticalParty.Fields.SHORT_NAME] = 1
            if query.projection.is_active:
                projection[PoliticalParty.Fields.IS_ACTIVE] = 1
            if query.projection.logo_url:
                projection[PoliticalParty.Fields.LOGO_URL] = 1

            # Build filters
            filters: Dict[str, Any] = {PoliticalParty.Fields.DELETED: False}
            if query.ids:
                filters[PoliticalParty.Fields.ID] = {"$in": query.ids}

            _LOGGER.debug(
                "Fetching parties from DB. Filters: %s, Projection: %s",
                filters,
                projection,
            )

            pipeline: List[Dict[str, Any]] = [{"$match": filters}]

            if query.projection.state_ids:
                projection["StateIds"] = 1
                state_stages = [
                    {
                        "$lookup": {
                            "from": CountryStateParty.__collection__,
                            "localField": PoliticalParty.Fields.ID,
                            "foreignField": CountryStateParty.Fields.PARTY_ID,
                            "pipeline": [
                                {"$match": {CountryStateParty.Fields.IS_ACTIVE: True}},
                                {
                                    "$project": {
                                        CountryStateParty.Fields.ID: 0,
                                        CountryStateParty.Fields.STATE_ID: 1,
                                    }
                                },
                            ],
                            "as": "StateIds",
                        }
                    },
                    {
                        "$addFields": {
                            "StateIds": {
                                "$filter": {
                                    "input": {
                                        "$map": {
                                            "input": "$StateIds",
                                            "as": "s",
                                            "in": f"$$s.{CountryStateParty.Fields.STATE_ID}",  # Fixed: Use the actual field name
                                        }
                                    },
                                    "as": "stateId",
                                    "cond": {
                                        "$and": [
                                            {"$ne": ["$$stateId", None]},
                                            {"$ne": ["$$stateId", ""]},
                                        ]
                                    },
                                }
                            }
                        }
                    },
                ]

                if query.skip_empty_states:
                    state_stages.append(
                        {
                            "$match": {"$expr": {"$gt": [{"$size": "$StateIds"}, 0]}}
                        }  # Fixed: Use $expr with $size
                    )

                pipeline.extend(state_stages)

            pipeline.append({"$project": projection})
            if query.skip:
                pipeline.append({"$skip": query.skip})
            if query.limit:
                pipeline.append({"$limit": query.limit})

            _LOGGER.debug("Pipeline %s", pipeline)
            cursor = self._party_repo.get_async_collection().aggregate(pipeline)

            items: List[ListItem] = []
            async for entity in cursor:
                model = ListItem(
                    id=str(entity.get(PoliticalParty.Fields.ID)),
                    name=entity.get(PoliticalParty.Fields.NAME),
                )
                if query.projection.short_name:
                    model.short_name = entity.get(PoliticalParty.Fields.SHORT_NAME)
                if query.projection.is_active:
                    model.is_active = entity.get(PoliticalParty.Fields.IS_ACTIVE)
                if query.projection.logo_url:
                    model.logo_url = entity.get(PoliticalParty.Fields.LOGO_URL)
                if query.projection.state_ids:
                    model.state_ids = entity.get("StateIds", [])

                items.append(model)

            await self._cache_store.set_async(cache_key, items)
            _LOGGER.debug(
                "Parties fetched from DB and cached. Key: %s, Count: %d",
                cache_key,
                len(items),
            )

            return items

        except Exception as exc:
            _LOGGER.exception("Error while handling ListQuery for parties: %s", exc)
            raise
