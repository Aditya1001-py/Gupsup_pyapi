from typing import Any, Dict, List, Optional
from pprint import pformat
from logging import getLogger
from abc import ABC, abstractmethod
from ..data.repository import Repository
from ..data.models.product import (
    Product,
    ProductPlan,
    ProductPrice,
    ProductTax,
    ProductExtendedAttribute,
)
from ..data.models.tax import Tax, TaxGroup
from ..core.base import UniqueId
from ..core.cache import CacheKey, ICacheStore
from ..core.utils import datetime_now
from ..schemas.enums import BillingPeriod, Visibility
from ..services.schemas.products import (
    ProductTaxItem,
    ValidateProductRequest,
    ValidateProductResponse,
)


_LOGGER = getLogger(__name__)


class IProductService(ABC):
    """Defines product service operations for tax retrieval and validation."""

    @abstractmethod
    async def get_taxes(
        self,
        country_id: UniqueId,
        product_ids: List[UniqueId],
        bypass_cache: bool = False,
    ) -> Dict[str, List[ProductTaxItem]]:
        """
        Get active taxes for given products in a specific country.

        Combines direct tax references and tax groups using a MongoDB aggregation
        pipeline. Can use cached data unless bypassed.

        Args:
          product_ids (List[str]): Product IDs to fetch taxes for.
          country_id (str): Country ID to filter tax records.
          bypass_cache (bool, optional): Bypass cache if True. Defaults to False.

        Returns:
          Dict[str, List[ProductTaxItem]]: Product ID → list of tax items.

        Raises:
          Exception: If data retrieval or aggregation fails.
        """
        raise NotImplementedError()

    @abstractmethod
    async def validate_async(
        self,
        country_id: UniqueId,
        products: List[ValidateProductRequest],
        include_inactive: bool = False,
        visibilities: Optional[List[Visibility]] = None,
        attribute_keys: Optional[List[str]] = None,
    ) -> Dict[str, List[ValidateProductResponse]]:
        """
        Validate and enrich products with pricing, plan, tax, and fee info.

        Applies filters, computes final sale price, attaches billing metadata,
        and returns enriched product details for billing workflows.

        Args:
          country_id (str): Country ID to filter products and pricing.
          products (List[ValidateProductRequest]): Product validation requests.
          include_inactive (bool, optional): Include inactive items. Defaults to False.
          visibilities (Optional[List[Visibility]], optional): Visibility filters. Defaults to PUBLIC and UNLISTED.
          attribute_keys (Optional[List[str]], optional): Extended attributes to include.

        Returns:
          Dict[str, List[ValidateProductResponse]]: Product ID → list of validated product details.

        Raises:
          ValueError: If products, plans, or prices are missing.
          Exception: If database aggregation or processing fails.
        """
        raise NotImplementedError()

    @abstractmethod
    def get_billing_cycles(
        self, cycles: Optional[int], period: Optional[BillingPeriod]
    ) -> int:
        """
        Get billing cycles for a given billing period.

        Args:
          cycles (Optional[int]): Explicit billing cycles, if any.
          period (BillingPeriod): Billing period enum.
        Returns:
          int: Number of billing cycles.
        Raises:
          NotImplementedError: If not implemented in subclass.
        """
        raise NotImplementedError()


class ProductValidationError(Exception):
    """Custom exception for product validation errors."""

    pass


class ProductService(IProductService):

    def __init__(
        self,
        cache_store: ICacheStore,
        product_repo: Repository[Product],
        product_plan_repo: Repository[ProductPlan],
        product_price_repo: Repository[ProductPrice],
        product_tax_repo: Repository[ProductTax],
        product_attribute_repo: Repository[ProductExtendedAttribute],
    ) -> None:
        self._cache_store = cache_store
        self._product_repo = product_repo
        self._product_plan_repo = product_plan_repo
        self._product_price_repo = product_price_repo
        self._product_tax_repo = product_tax_repo
        self._product_attribute_repo = product_attribute_repo

    async def get_taxes(
        self,
        country_id: UniqueId,
        product_ids: List[UniqueId],
        bypass_cache: bool = False,
    ) -> Dict[str, List[ProductTaxItem]]:
        """Retrieve applicable taxes for multiple products in a given country."""

        if not product_ids:
            _LOGGER.warning(
                "No product IDs provided to get_taxes(). Returning empty result."
            )
            return {}

        try:
            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{Product.__name__}:byids:{{0}}:taxes:{{1}}",
                    prefixes=[
                        f"{Product.__name__}:byids:",
                        f"{Product.__name__}:byids:{{0}}:",
                        f"{Product.__name__}:byids:{{0}}:taxes:",
                    ],
                ),
                [str(p) for p in product_ids],
                str(country_id),
            )

            if not bypass_cache:
                tax_maps = await self._cache_store.get_async(cache_key)
                if tax_maps is not None:
                    _LOGGER.debug(
                        "Cache hit for taxes. Product count: %d | Country: %s",
                        len(product_ids),
                        country_id,
                    )
                    return tax_maps

            _LOGGER.debug(
                "Fetching tax details for %d products in countryId '%s' (BypassCache=%s)",
                len(product_ids),
                country_id,
                bypass_cache,
            )

            pipeline = [
                {
                    "$match": {
                        ProductTax.F.DELETED: False,
                        ProductTax.F.IS_ACTIVE: True,
                        ProductTax.F.PRODUCT_ID: {"$in": product_ids},
                        ProductTax.F.COUNTRY_ID: country_id,
                    }
                },
                {
                    "$lookup": {
                        "from": TaxGroup.__collection__,
                        "localField": ProductTax.F.TAX_GROUP_ID,
                        "foreignField": TaxGroup.F.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    TaxGroup.F.IS_ACTIVE: True,
                                    TaxGroup.F.DELETED: False,
                                }
                            },
                            {
                                "$project": {
                                    TaxGroup.F.ID: 1,
                                    TaxGroup.F.TAX_IDS: 1,
                                }
                            },
                        ],
                        "as": "taxGroups",
                    }
                },
                {
                    "$addFields": {
                        "mergedTaxIds": {
                            "$setUnion": [
                                {
                                    "$cond": [
                                        {
                                            "$ifNull": [
                                                f"${ProductTax.F.TAX_ID}",
                                                False,
                                            ]
                                        },
                                        [f"${ProductTax.F.TAX_ID}"],
                                        [],
                                    ]
                                },
                                {
                                    "$reduce": {
                                        "input": "$taxGroups",
                                        "initialValue": [],
                                        "in": {
                                            "$setUnion": [
                                                "$$value",
                                                {"$ifNull": ["$$this.TAX_IDS", []]},
                                            ]
                                        },
                                    }
                                },
                            ]
                        }
                    }
                },
                {"$unwind": "$mergedTaxIds"},
                {
                    "$lookup": {
                        "from": Tax.__collection__,
                        "localField": "mergedTaxIds",
                        "foreignField": Tax.F.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    Tax.F.DELETED: False,
                                    Tax.F.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    Tax.F.ID: 1,
                                    Tax.F.TITLE: 1,
                                    Tax.F.PERCENTAGE: 1,
                                    Tax.F.DESCRIPTION: 1,
                                }
                            },
                        ],
                        "as": "taxDetail",
                    }
                },
                {"$unwind": "$taxDetail"},
                {
                    "$project": {
                        "_id": 0,
                        "id": f"$taxDetail.{Tax.F.ID}",
                        "title": f"$taxDetail.{Tax.F.TITLE}",
                        "percentage": f"$taxDetail.{Tax.F.PERCENTAGE}",
                        "description": f"$taxDetail.{Tax.F.DESCRIPTION}",
                        "productId": f"${ProductTax.F.PRODUCT_ID}",
                    }
                },
            ]

            results: Dict[str, List[ProductTaxItem]] = {}
            cursor = self._product_tax_repo.get_async_collection().aggregate(pipeline)
            async for it in cursor:
                if not isinstance(it, dict):
                    continue

                if (pid := it.get("productId")) is None:
                    continue

                results.setdefault(pid, []).append(
                    ProductTaxItem(
                        id=it.get("id"),
                        title=it.get("title"),
                        percentage=it.get("percentage"),
                        description=it.get("description"),
                    )
                )

            await self._cache_store.set_async(cache_key, results)
            return results

        except Exception:
            _LOGGER.exception(
                "Unexpected error while fetching taxes. Filters: %s",
                pformat(
                    {
                        "ProductIds": product_ids,
                        "CountryId": country_id,
                        "BypassCache": bypass_cache,
                    }
                ),
            )
            raise

    async def validate_async(
        self,
        country_id: UniqueId,
        products: List[ValidateProductRequest],
        include_inactive: bool = False,
        visibilities: Optional[List[Visibility]] = None,
        attribute_keys: Optional[List[str]] = None,
    ) -> Dict[str, List[ValidateProductResponse]]:
        """Validates and enriches product data with pricing, plan, tax, and fee details."""

        try:
            # --- Pre-check ---
            if not products:
                raise ProductValidationError("No products provided for validation.")

            now = datetime_now()
            product_ids = list({p.id for p in products})

            _LOGGER.debug(
                "Validating %d products for countryId=%s", len(product_ids), country_id
            )

            # --- Base filters ---
            visibility_ids = [
                v.value
                for v in (visibilities or [Visibility.PUBLIC, Visibility.UNLISTED])
            ]
            product_filters = {
                Product.F.ID: {"$in": product_ids},
                Product.F.DELETED: False,
            }
            price_filters: Dict[str, Any] = {ProductPrice.F.DELETED: False}

            if not include_inactive:
                product_filters[Product.F.IS_PUBLISHED] = True
                product_filters[Product.F.PUBLISHED_AT] = {"$lte": now}
                product_filters[Product.F.VISIBILITY_ID] = {"$in": visibility_ids}
                product_filters[Product.F.PAYMENT_STARTED_AT] = {"$lte": now}
                product_filters["$and"] = [
                    {
                        "$or": [
                            {Product.F.COUNTRY_IDS: {"$size": 0}},
                            {Product.F.COUNTRY_IDS: country_id},
                        ]
                    },
                    {
                        "$or": [
                            {Product.F.PAYMENT_CLOSED_AT: None},
                            {Product.F.PAYMENT_CLOSED_AT: {"$gt": now}},
                        ]
                    },
                ]

                price_filters[ProductPrice.F.STARTED_AT] = {"$lte": now}
                price_filters["$and"] = [
                    {
                        "$or": [
                            {ProductPrice.F.COUNTRY_IDS: {"$size": 0}},
                            {ProductPrice.F.COUNTRY_IDS: country_id},
                        ]
                    },
                    {
                        "$or": [
                            {ProductPrice.F.EXPIRED_AT: None},
                            {ProductPrice.F.EXPIRED_AT: {"$gt": now}},
                        ]
                    },
                ]

            # --- Build aggregation pipeline ---
            pipeline = [{"$match": product_filters}]

            # --- Join product plans ---
            product_plan_ids = list(
                {p.plan_id for p in products if p.plan_id is not None}
            )
            if product_plan_ids:
                plan_filters = {
                    ProductPlan.F.ID: {"$in": product_plan_ids},
                    ProductPlan.F.DELETED: False,
                }
                if not include_inactive:
                    plan_filters[ProductPlan.F.IS_PUBLISHED] = True
                    plan_filters[ProductPlan.F.PUBLISHED_AT] = {"$lte": now}
                    plan_filters[ProductPlan.F.VISIBILITY_ID] = {"$in": visibility_ids}
                    plan_filters[ProductPlan.F.PAYMENT_STARTED_AT] = {"$lte": now}
                    plan_filters["$and"] = [
                        {
                            "$or": [
                                {ProductPlan.F.COUNTRY_IDS: {"$size": 0}},
                                {ProductPlan.F.COUNTRY_IDS: country_id},
                            ]
                        },
                        {
                            "$or": [
                                {ProductPlan.F.PAYMENT_CLOSED_AT: None},
                                {ProductPlan.F.PAYMENT_CLOSED_AT: {"$gt": now}},
                            ]
                        },
                    ]

                pipeline.append(
                    {
                        "$lookup": {
                            "from": ProductPlan.__collection__,
                            "localField": Product.F.ID,
                            "foreignField": ProductPlan.F.PRODUCT_ID,
                            "pipeline": [{"$match": plan_filters}],
                            "as": "plans",
                        }
                    }
                )
                price_filters[ProductPrice.F.PLAN_ID] = {"$in": product_plan_ids}

            # --- Join product prices ---
            product_pricing_ids = list(
                {p.pricing_id for p in products if p.pricing_id is not None}
            )
            if product_pricing_ids:
                price_filters[ProductPrice.F.ID] = {"$in": product_pricing_ids}

            pipeline.append(
                {
                    "$lookup": {
                        "from": ProductPrice.__collection__,
                        "localField": Product.F.ID,
                        "foreignField": ProductPrice.F.PRODUCT_ID,
                        "pipeline": [
                            {"$match": price_filters},
                            {
                                "$sort": {
                                    ProductPrice.F.PLAN_ID: 1,
                                    ProductPrice.F.CREATED_AT: -1,
                                }
                            },
                        ],
                        "as": "prices",
                    }
                },
            )

            # --- Join extended attributes ---
            if attribute_keys:
                pipeline.append(
                    {
                        "$lookup": {
                            "from": ProductExtendedAttribute.__collection__,
                            "localField": Product.F.ID,
                            "foreignField": ProductExtendedAttribute.F.ENTITY_ID,
                            "pipeline": [
                                {
                                    "$match": {
                                        ProductExtendedAttribute.F.IS_ACTIVE: True,
                                        ProductExtendedAttribute.F.KEY: {
                                            "$in": attribute_keys
                                        },
                                    }
                                }
                            ],
                            "as": "attributes",
                        }
                    }
                )

            _LOGGER.debug(
                "Executing product validation aggregation pipeline: %s", pipeline
            )
            cursor = self._product_repo.get_async_collection().aggregate(pipeline)
            if not (entities := await cursor.to_list(None)):
                raise ProductValidationError("No products found for validation.")

            _LOGGER.debug("Fetched %d product documents from database.", len(entities))

            response_items: Dict[str, List[ValidateProductResponse]] = {
                str(pid): [] for pid in product_ids
            }

            # --- Process each product ---
            for entity in entities:
                product = self._product_repo.to_entity(entity)
                if not product or not product.id:
                    _LOGGER.warning("Skipping invalid product entity: %s", entity)
                    continue

                matched_items = [p for p in products if p.id == product.id]
                if not matched_items:
                    _LOGGER.debug("No matching request item for product %s", product.id)
                    continue

                plans = {
                    y.id: y
                    for y in (
                        self._product_plan_repo.to_entity(x)
                        for x in entity.get("plans", [])
                    )
                    if y and y.id
                }
                prices = {
                    y.id: y
                    for y in (
                        self._product_price_repo.to_entity(x)
                        for x in entity.get("prices", [])
                    )
                    if y and y.id
                }

                # --- Build response for each matched request ---
                for item in matched_items:
                    plan = plans.get(item.plan_id) if item.plan_id else None
                    if item.plan_id and not plan:
                        _LOGGER.error(
                            "Plan ID '%s' not found for product '%s'",
                            item.plan_id,
                            product.id,
                        )
                        raise ProductValidationError(
                            f"Plan with ID '{item.plan_id}' not found."
                        )

                    price = prices.get(item.pricing_id) if item.pricing_id else None
                    if item.pricing_id and not price:
                        _LOGGER.error(
                            "Price ID '%s' not found for product '%s'",
                            item.pricing_id,
                            product.id,
                        )
                        raise ProductValidationError(
                            f"Price with ID '{item.pricing_id}' not found."
                        )

                    # --- Sale price selection ---
                    sale_price = (
                        price.sale_price
                        if price and price.sale_price and price.sale_price > 0
                        else (
                            plan.sale_price
                            if plan
                            and plan.sale_price is not None
                            and plan.sale_price > 0
                            else (
                                plan.marked_price
                                if plan and plan.marked_price > 0
                                else (
                                    product.sale_price
                                    if product.sale_price is not None
                                    and product.sale_price > 0
                                    else product.marked_price
                                )
                            )
                        )
                    )

                    response_items[str(product.id)].append(
                        ValidateProductResponse(
                            id=product.id,
                            type=product.product_type,
                            parent_id=None,
                            plan_id=plan.id if plan else None,
                            pricing_id=price.id if price else None,
                            is_addon=False,
                            linked_plan_id=plan.linked_plan_id if plan else None,
                            sku=product.sku,
                            name=product.title,
                            plan_title=plan.title if plan else None,
                            description=product.description,
                            is_trial=plan.is_trial if plan else False,
                            billing_period=plan.billing_period if plan else None,
                            billing_interval=plan.billing_interval if plan else None,
                            billing_cycle_count=(
                                plan.billing_cycle_count if plan else None
                            ),
                            validity_days=plan.validity if plan else None,
                            buffer_validity_days=plan.buffer_validity if plan else None,
                            unit_price=product.unit_price_value,
                            unit_price_type=product.unit_price_type,
                            marked_price=(
                                plan.marked_price if plan else product.marked_price
                            ),
                            sale_price=sale_price,
                            tax_type=product.tax_type,
                            tax_hsn_code=product.hsn_code,
                            fee_type=product.fee_type,
                            fee_applied_type=product.fee_applied_type,
                            fee_percent=product.fee_percentage,
                            fee_price=product.fee_price,
                            attributes=(
                                [
                                    self._product_attribute_repo.to_entity(x)
                                    for x in attributes
                                ]
                                if (attributes := entity.get("attributes"))
                                else None
                            ),
                        )
                    )

                    _LOGGER.debug(
                        "Validated product %s (sale_price=%s)", product.id, sale_price
                    )

            return response_items

        except ProductValidationError:
            raise

        except Exception as exc:
            _LOGGER.exception(
                "Unexpected error while validating products. Filters: %s",
                pformat(
                    {
                        "Products": [p.id for p in products],
                        "CountryId": country_id,
                        "Visibilities": visibilities,
                        "IncludeInactive": include_inactive,
                    }
                ),
            )
            raise exc

    def get_billing_cycles(
        self, cycles: Optional[int], period: Optional[BillingPeriod]
    ) -> int:
        """Get billing cycles for a given billing period."""
        if cycles and cycles > 0:
            return cycles

        match period:
            case BillingPeriod.MONTHLY:
                return 36
            case BillingPeriod.WEEKLY:
                return 52
            case BillingPeriod.DAILY:
                return 30
            case BillingPeriod.YEARLY:
                return 5
        return 10
