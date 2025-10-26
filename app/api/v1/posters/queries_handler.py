from typing import Any, Dict, List
from datetime import datetime, timezone
from ....db.repository import Repository
from ....core.cache import ICacheStore
from ....core.utils import parse_bool, parse_enum, json_to_type
from ....core.base import BaseQueryHandler
from ....core.logging import get_logger
from ....dtos.common import GenericResult
from ....models.category import Category
from ....models.iconicleader import IconicLeaderImageType
from ....models.poster import (
    PosterType,
    Poster,
    PosterTemplate,
    PosterTemplateCategory,
    PosterCategoryMap,
    PosterExtendedAttribute,
    PosterTemplateConfigModelOld,
)
from ....models.politicalparty import PoliticalPartyPoster
from ....schemas.responses import PaginatedResponse, PaginatedPageInfo
from .queries import PaginatedQuery
from .responses import PaginatedItem, TemplateConfig


_LOGGER = get_logger(__name__)


class PaginatedQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        poster_repo: Repository[Poster],
        poster_template_repo: Repository[PosterTemplate],
        poster_template_category_repo: Repository[PosterTemplateCategory],
        poster_attribute_repo: Repository[PosterExtendedAttribute],
    ) -> None:
        self._cache_store = cache_store
        self._poster_repo = poster_repo
        self._poster_template_repo = poster_template_repo
        self._poster_template_category_repo = poster_template_category_repo
        self._poster_attribute_repo = poster_attribute_repo

    async def handle(
        self, query: PaginatedQuery
    ) -> GenericResult[PaginatedResponse[PaginatedItem]]:
        """ """
        try:
            # Check cache first if bypass_cache is not set
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if _items := await self._cache_store.get_async(cache_key):
                    return GenericResult(
                        succeeded=True,
                        data=PaginatedResponse.success(_items, PaginatedPageInfo),
                    )

            datetime_now = datetime.now(timezone.utc)
            pipeline = [
                # Step 1: Match active and published posters
                {
                    "$match": {
                        Poster.Fields.DELETED: False,
                        Poster.Fields.IS_ACTIVE: True,
                        Poster.Fields.IS_PUBLISHED: True,
                        Poster.Fields.IS_PRIVATE: False,
                        Poster.Fields.PUBLISHED_AT: {
                            "$exists": True,
                            "$lte": datetime_now,
                        },
                    }
                }
            ]

            # Step 2: Add category filtering if provided
            if query.category_ids:
                pipeline += [
                    {
                        "$lookup": {
                            "from": PosterCategoryMap.__collection__,
                            "localField": Poster.Fields.ID,
                            "foreignField": PosterCategoryMap.Fields.POSTER_ID,
                            "pipeline": [
                                {
                                    "$match": {
                                        PosterCategoryMap.Fields.IS_ACTIVE: True,
                                        PosterCategoryMap.Fields.CATEGORY_ID: {
                                            "$in": query.category_ids
                                        },
                                    }
                                },
                                {"$project": {PosterCategoryMap.Fields.CATEGORY_ID: 1}},
                            ],
                            "as": "categories",
                        }
                    },
                    {
                        "$match": {"categories": {"$ne": []}}
                    },  # Ensure categories are non-empty
                ]

            # Step 3: Add party and state filtering if provided
            if query.party_id and query.state_id:
                pipeline += [
                    {
                        "$lookup": {
                            "from": PoliticalPartyPoster.__collection__,
                            "localField": Poster.Fields.ID,
                            "foreignField": PoliticalPartyPoster.Fields.POSTER_ID,
                            "pipeline": [
                                {
                                    "$match": {
                                        PoliticalPartyPoster.Fields.IS_ACTIVE: True,
                                        PoliticalPartyPoster.Fields.PARTY_ID: query.party_id,
                                        "$or": [
                                            {
                                                PoliticalPartyPoster.Fields.STATE_IDS: {
                                                    "$exists": False
                                                }
                                            },
                                            {
                                                PoliticalPartyPoster.Fields.STATE_IDS: {
                                                    "$size": 0
                                                }
                                            },
                                            {
                                                PoliticalPartyPoster.Fields.STATE_IDS: {
                                                    "$in": [query.state_id]
                                                }
                                            },
                                        ],
                                    }
                                },
                                {"$project": {PoliticalPartyPoster.Fields.PARTY_ID: 1}},
                            ],
                            "as": "partyPosters",
                        }
                    },
                    {
                        "$match": {"partyPosters": {"$ne": []}}
                    },  # Ensure partyPosters are non-empty
                ]

            # Step 4: Sorting & Pagination
            pipeline += [
                {"$sort": {Poster.Fields.PUBLISHED_AT: -1, Poster.Fields.ID: -1}},
                {"$skip": query.skip},
                {"$limit": query.page_size},
                # Step 5: Add projection for output fields
                {
                    "$project": {
                        Poster.Fields.ID: 1,
                        Poster.Fields.TITLE: 1,
                        Poster.Fields.TYPE_ID: 1,
                        Poster.Fields.DESCRIPTION: 1,
                        Poster.Fields.POSTER_URL: 1,
                        Poster.Fields.VIDEO_URL: 1,
                        Poster.Fields.VIDEO_DOWNLOAD_URL: 1,
                        Poster.Fields.ALLOW_ICONIC_LEADERS: 1,
                        Poster.Fields.ICONIC_LEADERS_LIMIT: 1,
                        Poster.Fields.ICONIC_LEADERS_IMAGE_TYPE: 1,
                        Poster.Fields.TEMPLATE_IDS: 1,
                        Poster.Fields.CREATED_AT: 1,
                        Poster.Fields.PUBLISHED_AT: 1,
                        Poster.Fields.IS_PREMIUM: 1,
                    }
                },
            ]
            cursor = self._poster_repo.get_async_collection().aggregate(
                pipeline, allowDiskUse=True
            )
            entities = await cursor.to_list(None)
            if not entities:
                return GenericResult(
                    succeeded=True, data=PaginatedResponse.empty(PaginatedPageInfo)
                )

            template_ids = set()
            template_category_ids = set()
            poster_ids: List[str] = []
            items: List[PaginatedItem] = []
            for ent in entities:
                type_id = ent.get(Poster.Fields.TYPE_ID, PosterType.PHOTO.value)
                model = PaginatedItem(
                    id=ent.get(Poster.Fields.ID),
                    title=ent.get(Poster.Fields.TITLE),
                    type=parse_enum(PosterType, type_id),
                    description=ent.get(Poster.Fields.DESCRIPTION),
                    poster_url=ent.get(Poster.Fields.POSTER_URL),
                    video_url=ent.get(Poster.Fields.VIDEO_URL),
                    video_download_url=ent.get(Poster.Fields.VIDEO_DOWNLOAD_URL),
                    allow_leaders=parse_bool(
                        ent.get(Poster.Fields.ALLOW_ICONIC_LEADERS), False
                    ),
                    template_ids=ent.get(Poster.Fields.TEMPLATE_IDS, []),
                    created_at=ent.get(Poster.Fields.CREATED_AT),
                    published_at=ent.get(Poster.Fields.PUBLISHED_AT),
                    is_premium=ent.get(Poster.Fields.IS_PREMIUM, True),
                )

                if model.allow_leaders:
                    model.leaders_limit = ent.get(Poster.Fields.ICONIC_LEADERS_LIMIT)
                    model.leaders_image_type = parse_enum(
                        IconicLeaderImageType,
                        ent.get(Poster.Fields.ICONIC_LEADERS_IMAGE_TYPE),
                    )

                template_ids.update(model.template_ids)
                poster_ids.append(model.id)
                items.append(model)

            pipeline = [
                {
                    "$match": {
                        PosterTemplateCategory.Fields.CATEGORY_ID: {
                            "$in": list(template_category_ids)
                        }
                    }
                },
                {
                    "$lookup": {
                        "from": Category.__collection__,
                        "localField": PosterTemplateCategory.Fields.CATEGORY_ID,
                        "foreignField": Category.Fields.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    Category.Fields.DELETED: False,
                                    Category.Fields.IS_ACTIVE: True,
                                }
                            },
                            {"$project": {f"{Category.Fields.ID}": 1}},
                        ],
                        "as": "category",
                    }
                },
                {"$unwind": {"path": "$category", "preserveNullAndEmptyArrays": False}},
                {
                    "$group": {
                        "_id": f"${PosterTemplateCategory.Fields.CATEGORY_ID}",
                        "tIds": {
                            "$addToSet": f"${PosterTemplateCategory.Fields.TEMPLATE_ID}"
                        },
                    }
                },
            ]

            cursor = (
                self._poster_template_category_repo.get_async_collection().aggregate(
                    pipeline
                )
            )
            template_category_tids_map = {}
            for ent in await cursor.to_list():
                tids = ent.get("tIds", [])
                template_category_tids_map[ent.get("_id")] = tids
                template_ids.update(tids)

            cursor = self._poster_template_repo.get_async_collection().find(
                {
                    PosterTemplate.Fields.DELETED: False,
                    PosterTemplate.Fields.IS_ACTIVE: True,
                    PosterTemplate.Fields.ID: {"$in": list(template_ids)},
                },
                {PosterTemplate.Fields.ID: 1},
            )
            entities = await cursor.to_list()
            template_ids = [record.get(PosterTemplate.Fields.ID) for record in entities]

            pipeline = [
                {
                    "$match": {
                        PosterExtendedAttribute.Fields.ENTITY_ID: {"$in": poster_ids},
                        PosterExtendedAttribute.Fields.IS_ACTIVE: True,
                        PosterExtendedAttribute.Fields.KEY: PosterExtendedAttribute.Keys.TEMPLATE_CONFIG,
                    }
                },
                {
                    "$project": {
                        PosterExtendedAttribute.Fields.ID: 1,
                        PosterExtendedAttribute.Fields.KEY: 1,
                        PosterExtendedAttribute.Fields.EXTERNAL_ID: 1,
                        PosterExtendedAttribute.Fields.ENTITY_ID: 1,
                        PosterExtendedAttribute.Fields.JSON_VAL: 1,
                    }
                },
            ]

            cursor = self._poster_attribute_repo.get_async_collection().aggregate(
                pipeline
            )
            attribute_dict: Dict[str, List[Any]] = {}
            for it in await cursor.to_list(length=None):
                entity_id = it.get(PosterExtendedAttribute.Fields.ENTITY_ID)
                if entity_id not in attribute_dict:
                    attribute_dict[entity_id] = []
                attribute_dict[entity_id].append(it)

            for it in items:
                _tids = set(it.template_ids)
                for tcid in it._template_category_ids:
                    tids = template_category_tids_map.get(tcid, [])
                    _tids.update(tids)

                it.template_ids = [tid for tid in _tids if tid in template_ids]
                if attrs := attribute_dict.get(it.id):
                    template_config_attr = next(
                        (
                            x
                            for x in attrs
                            if x.get(PosterExtendedAttribute.Fields.KEY)
                            == PosterExtendedAttribute.Keys.TEMPLATE_CONFIG
                            and not x.get(PosterExtendedAttribute.Fields.EXTERNAL_ID)
                        ),
                        {},
                    )
                    if config_json := template_config_attr.get(
                        PosterExtendedAttribute.Fields.JSON_VAL
                    ):
                        config = json_to_type(PosterTemplateConfigModelOld, config_json)
                        it.template_config = TemplateConfig.from_model(config)
            
            await query.remove_on_bypass_async(self._cache_store)
            await self._cache_store.set_async(cache_key, items)
            
            response = PaginatedResponse.success(items, PaginatedPageInfo)
            return GenericResult(succeeded=True, data=response)

        except Exception as e:
            _LOGGER.exception("Error retrieving posters")
            return GenericResult.fail([f"Error retrieving posters", str(e)])
