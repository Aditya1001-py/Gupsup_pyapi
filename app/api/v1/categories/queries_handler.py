from typing import List
from pprint import pformat
from datetime import datetime, timezone
from fastapi import HTTPException
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR
from ....db.repository import Repository
from ....models.category import (
    Category,
    CategoryType,
    CategoryExtendedAttribute,
    PosterCategoryVisibilityRuleModel,
    PosterCategoryVisibilityRuleType,
)
from ....models.localization import LocalizedProperty
from ....models.countrystate import CountryState
from ....core.logging import get_logger
from ....core.base import BaseQueryHandler
from ....core.cache import ICacheStore
from ....core.utils import (
    json_to_type,
    datetime_now,
    DEFAULT_OFFSET,
)
from .queries import CategoriesQuery
from .responses import TimeWindow, CategoryItem

_LOGGER = get_logger(__name__)


class CategoriesQueryHandler(BaseQueryHandler):

    def __init__(
        self,
        cache_store: ICacheStore,
        category_repo: Repository[Category],
        state_repo: Repository[CountryState],
    ) -> None:
        self._cache_store = cache_store
        self._category_repo = category_repo
        self._state_repo = state_repo

    async def handle(self, query: CategoriesQuery) -> List[CategoryItem]:
        try:
            _LOGGER.debug("Handling CategoriesQuery: %s", query)
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                categories = await self._cache_store.get_async(cache_key)
                if categories is not None:
                    _LOGGER.debug("CategoriesQuery cache hit: %s", cache_key)
                    return categories

            match_filters = {
                Category.Fields.IS_ACTIVE: True,
                Category.Fields.DELETED: False,
                Category.Fields.TYPE_ID: query.type_id,
            }

            if query.state_id is not None:
                match_filters[Category.Fields.TYPE_ID] = CategoryType.I.PANCHAYAT_CHUNAV_CATEGORY
                state = await self._state_repo.get_async_collection().find_one(
                    {
                        CountryState.Fields.ID: query.state_id,
                        CountryState.Fields.IS_ACTIVE: True,
                        CountryState.Fields.DELETED: False,
                    },
                    {
                        CountryState.Fields.ID: 1,
                        CountryState.Fields.PCP_CATEGORY_IDS: 1,
                    },
                )
                if state is None:
                    _LOGGER.debug("No active state found with ID: %s", query.state_id)
                    return []

                match_filters[Category.Fields.ID] = {
                    "$in": state.get(CountryState.Fields.PCP_CATEGORY_IDS, [])
                }

            pipeline = [
                {"$match": match_filters},
                {
                    "$lookup": {
                        "from": LocalizedProperty.__collection__,
                        "localField": Category.Fields.ID,
                        "foreignField": LocalizedProperty.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    LocalizedProperty.Fields.LANGUAGE_ID: query.language_id,
                                    LocalizedProperty.Fields.LOCALE_KEY_GROUP: Category.__name__,
                                    LocalizedProperty.Fields.DELETED: False,
                                    LocalizedProperty.Fields.IS_ACTIVE: True,
                                    LocalizedProperty.Fields.LOCALE_KEY: Category.Fields.TITLE,
                                }
                            },
                            {
                                "$project": {
                                    LocalizedProperty.Fields.ID: 1,
                                    LocalizedProperty.Fields.ENTITY_ID: 1,
                                    LocalizedProperty.Fields.LOCALE_KEY: 1,
                                    LocalizedProperty.Fields.LOCALE_VALUE: 1,
                                }
                            },
                        ],
                        "as": "localizedData",
                    },
                },
                {"$match": {"localizedData": {"$ne": []}}},
                {
                    "$lookup": {
                        "from": CategoryExtendedAttribute.__collection__,
                        "localField": Category.Fields.ID,
                        "foreignField": CategoryExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    CategoryExtendedAttribute.Fields.KEY: {
                                        "$in": [
                                            CategoryExtendedAttribute.K.PC.ICON_NAME,
                                            CategoryExtendedAttribute.K.PC.ICON_IMAGE_URL,
                                            CategoryExtendedAttribute.K.PC.VISIBILITY_RULE,
                                        ]
                                    },
                                    CategoryExtendedAttribute.Fields.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    CategoryExtendedAttribute.Fields.ID: 1,
                                    CategoryExtendedAttribute.Fields.KEY: 1,
                                    CategoryExtendedAttribute.Fields.TEXT: 1,
                                    CategoryExtendedAttribute.Fields.JSON_VAL: 1,
                                }
                            },
                        ],
                        "as": "attributes",
                    }
                },
                {
                    "$project": {
                        Category.Fields.ID: 1,
                        Category.Fields.TITLE: 1,
                        Category.Fields.SORTING_ORDER: 1,
                        "localizedData": 1,
                        "attributes": 1,
                    }
                },
            ]
            _LOGGER.debug("CategoriesQuery Pipeline: %s", pformat(pipeline))
            cursor = self._category_repo.get_async_collection().aggregate(pipeline)

            entities = await cursor.to_list(None)
            _LOGGER.debug("Fetched %d category entities from DB", len(entities))

            categories: List[CategoryItem] = []
            now = datetime_now(timezone(DEFAULT_OFFSET))
            current_weekday = now.strftime("%A")
            for ent in entities:
                localized_title = next(
                    (
                        x
                        for x in ent.get("localizedData", [])
                        if x.get(LocalizedProperty.Fields.LOCALE_KEY)
                        == Category.Fields.TITLE
                    ),
                    None,
                )

                category = CategoryItem(
                    id=ent.get(Category.Fields.ID),
                    title=(
                        title
                        if localized_title
                        and (
                            title := localized_title.get(
                                LocalizedProperty.Fields.LOCALE_VALUE
                            )
                        )
                        and isinstance(title, str)
                        else ent.get(Category.Fields.TITLE)
                    ),
                )

                category.sorting_order = ent.get(Category.Fields.SORTING_ORDER)

                visibility_rules: List[PosterCategoryVisibilityRuleModel] = []
                for it in ent.get("attributes", []):
                    match (str(it.get(CategoryExtendedAttribute.Fields.KEY))):
                        case CategoryExtendedAttribute.K.PC.VISIBILITY_RULE:
                            visibility_rules.append(
                                json_to_type(
                                    PosterCategoryVisibilityRuleModel,
                                    it.get(CategoryExtendedAttribute.Fields.JSON_VAL),
                                )
                            )

                        case CategoryExtendedAttribute.K.PC.ICON_NAME:
                            category.icon_name = it.get(
                                CategoryExtendedAttribute.Fields.TEXT
                            )

                        case CategoryExtendedAttribute.K.PC.ICON_IMAGE_URL:
                            category.icon_image_url = it.get(
                                CategoryExtendedAttribute.Fields.TEXT
                            )

                is_visible = True
                for rule in visibility_rules:
                    match rule.type_id:
                        case PosterCategoryVisibilityRuleType.DAY_OF_WEEK:
                            if isinstance(rule.value, str):
                                valid_days = set(map(str.strip, rule.value.split(",")))
                                is_visible = current_weekday in valid_days

                        case PosterCategoryVisibilityRuleType.BEFORE_DATE:
                            if (
                                isinstance(rule.value, datetime)
                                and rule.value.tzinfo is not None
                                and now >= rule.value
                            ):
                                is_visible = False

                        case PosterCategoryVisibilityRuleType.AFTER_DATE:
                            if (
                                isinstance(rule.value, datetime)
                                and rule.value.tzinfo is not None
                                and now < rule.value
                            ):
                                is_visible = False

                        case PosterCategoryVisibilityRuleType.TIME_WINDOW:
                            parts = (
                                list(map(str.strip, rule.value.split("#")))
                                if isinstance(rule.value, str)
                                else []
                            )
                            if len(parts) == 2:
                                if not category.visibility_windows:
                                    category.visibility_windows = []
                                category.visibility_windows.append(
                                    TimeWindow(start=parts[0], end=parts[1])
                                )

                if not is_visible:
                    _LOGGER.debug(
                        "CategoriesQuery: visibility rule rejected category. ID: %s, Title: %s",
                        category.id,
                        category.title,
                    )
                    continue

                categories.append(category)

            categories.sort(
                key=lambda x: x.sorting_order if x.sorting_order != 0 else float("inf")
            )

            await self._cache_store.set_async(cache_key, categories)
            _LOGGER.debug(
                "CategoriesQuery handled successfully with %d items", len(categories)
            )
            return categories

        except Exception:
            _LOGGER.exception(
                "Error occurred while handling CategoriesQuery: %s", pformat(query)
            )
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred while processing the request.",
            )
