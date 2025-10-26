from typing import List
from ....db.repository import Repository
from ....core.cache import ICacheStore
from ....core.utils import parse_enum, datetime_now
from ....core.base import BaseQueryHandler
from ....core.logging import get_logger
from ....services.products import IProductService
from ....models.product import (
    Product,
    ProductPrice,
    ProductType,
    ProductPlan,
    ProductExtendedAttribute,
)
from ....models.poster import PosterType
from ....enums.common import Visibility
from ....enums.payment import TaxType, UnitPriceType
from ....dtos.common import GenericResult
from .queries import SubscriptionPlansQuery
from .responses import (
    TaxItem,
    SubscriptionPlanTrialDetail,
    SubscriptionPlanItem,
    SubscriptionPlanResponse,
)

_LOGGER = get_logger(__name__)


class SubscriptionPlansQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        product_service: IProductService,
        product_repo: Repository[Product],
        product_price_repo: Repository[ProductPrice],
    ) -> None:
        self._cache_store = cache_store
        self._product_repo = product_repo
        self._product_price_repo = product_price_repo
        self._product_service = product_service

    async def handle(
        self, query: SubscriptionPlansQuery
    ) -> GenericResult[SubscriptionPlanResponse]:

        try:

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=response)

            attribute_keys = [ProductExtendedAttribute.Keys.SUBSCRIPTION_SCREEN_BG_URL]
            if query.poster_type == PosterType.PHOTO:
                attribute_keys.extend(
                    [
                        ProductExtendedAttribute.Keys.PHOTO_POSTER_TITLE_TEXT,
                        ProductExtendedAttribute.Keys.PHOTO_POSTER_FREE_TITLE_TEXT,
                    ]
                )
            elif query.poster_type == PosterType.VIDEO:
                attribute_keys.extend(
                    [
                        ProductExtendedAttribute.Keys.VIDEO_POSTER_TITLE_TEXT,
                        ProductExtendedAttribute.Keys.VIDEO_POSTER_FREE_TITLE_TEXT,
                    ]
                )

            dtnow = datetime_now()
            pipeline = [
                {
                    "$match": {
                        Product.Fields.ID: query.id,
                        Product.Fields.DELETED: False,
                        Product.Fields.IS_PUBLISHED: True,
                        Product.Fields.TYPE_ID: ProductType.SUBSCRIPTION.value,
                        Product.Fields.VISIBILITY_ID: Visibility.PUBLIC.value,
                        Product.Fields.PUBLISHED_AT: {"$exists": True, "$lte": dtnow},
                        "$or": [
                            {Product.Fields.COUNTRY_IDS: {"$size": 0}},
                            {Product.Fields.COUNTRY_IDS: query.country_id},
                        ],
                    }
                },
                {
                    "$project": {
                        Product.Fields.ID: 1,
                        Product.Fields.TITLE: 1,
                        Product.Fields.TAX_TYPE_ID: 1,
                        Product.Fields.PAYMENT_STARTED_AT: 1,
                        Product.Fields.PAYMENT_CLOSED_AT: 1,
                        Product.Fields.ALLOW_OFFERS: 1,
                        Product.Fields.ALLOW_REFERRALS: 1,
                        Product.Fields.UNIT_PRICE_TYPE_ID: 1,
                    }
                },
                {
                    "$lookup": {
                        "from": ProductPlan.__collection__,
                        "localField": Product.Fields.ID,
                        "foreignField": ProductPlan.Fields.PRODUCT_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    ProductPlan.Fields.DELETED: False,
                                    ProductPlan.Fields.IS_PUBLISHED: True,
                                    ProductPlan.Fields.VISIBILITY_ID: Visibility.PUBLIC.value,
                                    "$and": [
                                        {
                                            "$or": [
                                                {
                                                    ProductPlan.Fields.PUBLISHED_AT: {
                                                        "$exists": False
                                                    }
                                                },
                                                {
                                                    ProductPlan.Fields.PUBLISHED_AT: {
                                                        "$lte": dtnow
                                                    }
                                                },
                                            ]
                                        },
                                        {
                                            "$or": [
                                                {
                                                    ProductPlan.Fields.COUNTRY_IDS: {
                                                        "$size": 0
                                                    }
                                                },
                                                {
                                                    ProductPlan.Fields.COUNTRY_IDS: query.country_id
                                                },
                                            ]
                                        },
                                    ],
                                }
                            },
                            {
                                "$addFields": {
                                    "sortKey": {
                                        "$cond": [
                                            {
                                                "$eq": [
                                                    f"${ProductPlan.Fields.SORTING_ORDER}",
                                                    0,
                                                ]
                                            },
                                            float("inf"),  # push 0 to the end
                                            f"${ProductPlan.Fields.SORTING_ORDER}",
                                        ]
                                    }
                                }
                            },
                            {"$sort": {"sortKey": 1}},
                            {
                                "$project": {
                                    ProductPlan.Fields.ID: 1,
                                    ProductPlan.Fields.TITLE: 1,
                                    ProductPlan.Fields.DESCRIPTION: 1,
                                    ProductPlan.Fields.MARKED_PRICE: 1,
                                    ProductPlan.Fields.SALE_PRICE: 1,
                                    ProductPlan.Fields.VALIDITY: 1,
                                    ProductPlan.Fields.IS_TRIAL: 1,
                                    ProductPlan.Fields.LINKED_PLAN_ID: 1,
                                    ProductPlan.Fields.UNIT_PRICE_VALUE: 1,
                                    ProductPlan.Fields.PAYMENT_STARTED_AT: 1,
                                    ProductPlan.Fields.PAYMENT_CLOSED_AT: 1,
                                    ProductPlan.Fields.ALLOW_OFFERS: 1,
                                    ProductPlan.Fields.ALLOW_REFERRALS: 1,
                                }
                            },
                        ],
                        "as": "plans",
                    }
                },
                {
                    "$lookup": {
                        "from": ProductExtendedAttribute.__collection__,
                        "localField": Product.Fields.ID,
                        "foreignField": ProductExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    ProductExtendedAttribute.Fields.KEY: {
                                        "$in": attribute_keys
                                    },
                                    ProductExtendedAttribute.Fields.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    ProductExtendedAttribute.Fields.ID: 1,
                                    ProductExtendedAttribute.Fields.KEY: 1,
                                    ProductExtendedAttribute.Fields.TEXT: 1,
                                }
                            },
                        ],
                        "as": "attributes",
                    }
                },
            ]

            _LOGGER.debug("Product Pipeline: %s",  pipeline)
            cursor = self._product_repo.get_async_collection().aggregate(pipeline)
            entity = next(iter(await cursor.to_list(None)), None)
            if not entity:
                return GenericResult.fail(
                    [f"No product found with the provided ID [{query.id}]."]
                )

            taxes_result = await self._product_service.get_taxes(
                product_id=query.id,
                country_id=query.country_id,
                bypass_cache=query.bypass_cache,
            )
            if not taxes_result.succeeded:
                return GenericResult.fail(
                    messages=[
                        f"Failed to get tax detail of product Id: {query.id}"
                    ].extend(taxes_result.messages or [])
                )

            allow_coupons = entity.get(Product.Fields.ALLOW_OFFERS)
            allow_referrals = entity.get(Product.Fields.ALLOW_REFERRALS)
            unit_price_type = parse_enum(
                UnitPriceType, entity.get(Product.Fields.UNIT_PRICE_TYPE_ID)
            )
            plans: List[SubscriptionPlanItem] = []
            for it in entity.get("plans", []):
                model = SubscriptionPlanItem(
                    id=it.get(ProductPlan.Fields.ID),
                    title=it.get(ProductPlan.Fields.TITLE),
                    description=it.get(ProductPlan.Fields.DESCRIPTION),
                    marked_price=it.get(ProductPlan.Fields.MARKED_PRICE),
                    sale_price=it.get(ProductPlan.Fields.SALE_PRICE, 0),
                    validity=it.get(ProductPlan.Fields.VALIDITY),
                    allow_coupons=(
                        it.get(ProductPlan.Fields.ALLOW_OFFERS)
                        if allow_coupons
                        else False
                    ),
                    allow_referrals=(
                        it.get(ProductPlan.Fields.ALLOW_REFERRALS)
                        if allow_referrals
                        else False
                    ),
                    unit_price_detail=unit_price_type.format_price(
                        it.get(ProductPlan.Fields.UNIT_PRICE_VALUE)
                    ),
                )

                if it.get(ProductPlan.Fields.IS_TRIAL, False):
                    model.linked_plan_id = it.get(ProductPlan.Fields.LINKED_PLAN_ID)

                plans.append(model)

            pipeline = [
                {
                    "$match": {
                        ProductPrice.Fields.PRODUCT_ID: query.id,
                        ProductPrice.Fields.DELETED: False,
                        ProductPrice.Fields.IS_ACTIVE: True,
                        ProductPrice.Fields.PLAN_ID: {"$in": [x.id for x in plans]},
                        "$and": [
                            {
                                "$or": [
                                    {
                                        ProductPrice.Fields.STARTED_AT: {
                                            "$exists": False
                                        }
                                    },
                                    {ProductPrice.Fields.STARTED_AT: {"$lte": dtnow}},
                                ]
                            },
                            {
                                "$or": [
                                    {
                                        ProductPrice.Fields.EXPIRED_AT: {
                                            "$exists": False
                                        }
                                    },
                                    {ProductPrice.Fields.EXPIRED_AT: {"$gte": dtnow}},
                                ]
                            },
                        ],
                        "$or": [
                            {ProductPrice.Fields.COUNTRY_IDS: {"$size": 0}},
                            {ProductPrice.Fields.COUNTRY_IDS: query.country_id},
                        ],
                    }
                },
                {"$sort": {ProductPrice.Fields.CREATED_AT: -1}},
                {
                    "$group": {
                        "_id": f"${ProductPrice.Fields.PLAN_ID}",  # Group by planId
                        "price": {"$first": "$$ROOT"},  # Take the first document
                    }
                },
                {
                    "$project": {
                        "_id": 1,
                        "priceData": {
                            "id": f"$price.{ProductPrice.Fields.ID}",
                            "salePrice": f"$price.{ProductPrice.Fields.SALE_PRICE}",
                            "allowOffers": f"$price.{ProductPrice.Fields.ALLOW_OFFERS}",
                            "allowReferrals": f"$price.{ProductPrice.Fields.ALLOW_REFERRALS}",
                            "unitPriceValue": f"$price.{ProductPrice.Fields.UNIT_PRICE_VALUE}",
                        },
                    }
                },
            ]
            cursor = self._product_price_repo.get_async_collection().aggregate(pipeline)
            prices = {x["_id"]: x["priceData"] for x in await cursor.to_list(None)}
            _LOGGER.debug(f"Price Dictionary:", extra=prices)

            tax_type = parse_enum(TaxType, entity.get(Product.Fields.TAX_TYPE_ID))
            tax_percentage = sum(x.percentage for x in taxes_result.data or [])
            _LOGGER.debug(f"Tax Percentage: {tax_percentage}")

            for it in plans:
                if it.sale_price == 0:
                    it.sale_price = int(it.marked_price)

                if price := prices.get(it.id, None):
                    it.pricing_id = price["id"]
                    it.sale_price = price["salePrice"]
                    it.allow_coupons = (
                        price["allowOffers"] if it.allow_coupons else False
                    )
                    it.allow_referrals = (
                        price["allowReferrals"] if it.allow_referrals else False
                    )
                    it.unit_price_detail = unit_price_type.format_price(
                        price["unitPriceValue"]
                    )

                if it.marked_price and it.marked_price > it.sale_price:
                    it.discount_amount = it.marked_price - it.sale_price
                    it.discount_percentage = round(
                        (it.discount_amount * 100) / it.marked_price, 2
                    )
                    it.has_discount = True

                if tax_type == TaxType.INCLUDED:
                    cost_price = (it.sale_price * 100) // (100 + tax_percentage)
                    it.tax_amount = int(it.sale_price - cost_price)
                elif tax_type == TaxType.EXCLUDED:
                    it.tax_amount = int((it.sale_price * tax_percentage) // 100)
                    it.sale_price += it.tax_amount

            for it in [x for x in plans if x.is_trail]:
                plan = next((x for x in plans if it.linked_plan_id == x.id), None)
                if not plan:
                    continue

                plan.has_trial = True
                plan.trial_detail = SubscriptionPlanTrialDetail(
                    id=it.id,
                    title=it.title,
                    description=it.description,
                    price=it.sale_price,
                    pricing_id=it.pricing_id,
                    tax_amount=it.tax_amount,
                    validity=int(it.validity or 0),
                )

            attributes = {
                x[ProductExtendedAttribute.Fields.KEY]: x[
                    ProductExtendedAttribute.Fields.TEXT
                ]
                for x in entity.get("attributes", [])
            }

            response = SubscriptionPlanResponse(
                product_id=query.id,
                product_title=entity.get(Product.Fields.TITLE),
                country_id=query.country_id,
                screen_bg_url=attributes.get(
                    ProductExtendedAttribute.Keys.SUBSCRIPTION_SCREEN_BG_URL
                ),
                plans=[x for x in plans if not x.is_trail],
                taxes=[
                    TaxItem(id=x.id, title=x.title, percentage=x.percentage)
                    for x in taxes_result.data or []
                ],
                tax_type=tax_type,
            )

            # Mapping poster types to their respective attribute keys
            poster_keys = {
                PosterType.PHOTO: {
                    "title": ProductExtendedAttribute.Keys.PHOTO_POSTER_TITLE_TEXT,
                    "freeTitle": ProductExtendedAttribute.Keys.PHOTO_POSTER_FREE_TITLE_TEXT,
                },
                PosterType.VIDEO: {
                    "title": ProductExtendedAttribute.Keys.VIDEO_POSTER_TITLE_TEXT,
                    "freeTitle": ProductExtendedAttribute.Keys.VIDEO_POSTER_FREE_TITLE_TEXT,
                },
            }

            if query.poster_type in poster_keys:
                keys = poster_keys[query.poster_type]
                response.title = attributes.get(keys["title"], response.title)
                response.free_title = attributes.get(
                    keys["freeTitle"], response.free_title
                )

            await self._cache_store.set_async(cache_key, response)
            return GenericResult(succeeded=True, data=response)

        except Exception as e:
            _LOGGER.exception(
                "An error occurred while retrieving product plans.",
                extra={"query": query},
            )
            return GenericResult.fail(
                ["Unable to fetch subscription plans. Please try again later.", str(e)]
            )
