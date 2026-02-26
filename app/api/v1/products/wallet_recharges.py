from typing import Dict, List, Optional
from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR
from asyncio import gather as asyncio_gather

from ....core.cache import ICacheStore
from ....core.utils import parse_enum, datetime_now
from ....core.base import UniqueId, BaseQueryHandler
from ....core.constants import WALLET_RECHARGE_PRODUCTS_LIMIT
from ....data.repository import Repository
from ....data.models.product import (
    Product,
    ProductPrice,
    ProductType,
)
from ....data.models.taxonomy import Taxonomy, TaxonomyTerm, TaxonomyRelation
from ....schemas.queries import BaseQuery, CacheableModel
from ....schemas.responses import BaseResponse
from ....schemas.enums import Visibility, TaxType
from ....services.products import IProductService

_LOGGER = getLogger(__name__)


class WalletRechargesQuery(BaseQuery, CacheableModel):
    """Query to get paginated wallet recharge products."""

    __cache_key__ = f"{Product.__name__}:walletrecharges:"

    country_id: UniqueId = Field(
        default=UniqueId("64d6c9118312cbbe140a8daf"),
        description="Country identifier for localized pricing.",
    )
    conversation_id: Optional[UniqueId] = Field(
        default=None,
        description="Conversation identifier for context-aware pricing.",
    )


class TagModel(BaseResponse):
    """Model representing a tag associated with a product."""

    id: UniqueId = Field(..., description="Unique identifier of the tag.")
    name: str = Field(..., description="Name of the tag.")


class TaxModel(BaseResponse):
    """Represents a tax item with its details."""

    id: UniqueId = Field(..., description="Unique identifier for the tax item.")
    title: str = Field(..., description="Name of the tax item.")
    percentage: float = Field(
        ..., ge=0, le=100, description="Tax percentage applied to the item."
    )


class WalletRechargeItem(BaseResponse):
    id: UniqueId = Field(
        ..., description="Unique identifier of the wallet recharge product."
    )
    type: ProductType = Field(
        default=ProductType.DIGITAL_COINS,
        description="Type of the product (should be WALLET_RECHARGE).",
    )
    title: str = Field(..., description="Title of the wallet recharge product.")
    description: Optional[str] = Field(
        default=None, description="Description of the wallet recharge product."
    )
    coins: int = Field(..., description="Number of digital coins provided.")
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the pricing plan."
    )
    marked_price: int = Field(
        ...,
        ge=0,
        description="Original price before discount (smallest currency unit).",
    )
    sale_price: Optional[int] = Field(
        default=None, description="Final selling price (smallest currency unit)."
    )
    has_discount: bool = Field(
        default=False, description="Indicates if the product has a discount applied."
    )
    discount_amount: Optional[int] = Field(
        default=None,
        description="Absolute discount deducted from the marked price (smallest currency unit).",
    )
    discount_percentage: Optional[float] = Field(
        default=None, description="Percentage discount applied to the marked price."
    )
    allow_coupons: bool = Field(
        default=False,
        description="Indicates if coupons can be applied to this product.",
    )
    allow_referrals: bool = Field(
        default=False,
        description="Indicates if referrals can be applied to this product.",
    )
    show_taxes: bool = Field(
        default=False,
        description="Indicates if taxes should be displayed for this product.",
    )
    tax_type: TaxType = Field(
        default=TaxType.INCLUDED, description="Type of tax applied to this product."
    )
    taxes: Optional[List[TaxModel]] = Field(
        default=None, description="List of tax items applicable to this product."
    )
    tag: Optional[TagModel] = Field(
        default=None, description="Tag associated with this wallet recharge product."
    )


class WalletRechargesResponse(BaseResponse):
    """Response model for wallet recharge products."""

    country_id: UniqueId = Field(
        default=UniqueId("64d6c9118312cbbe140a8daf"),
        description="Country identifier for which the wallet recharge products are listed.",
    )
    products: List[WalletRechargeItem] = Field(
        default_factory=list,
        description="List of wallet recharge products.",
    )


class WalletRechargesQueryHandler(BaseQueryHandler):

    def __init__(
        self,
        cache_store: ICacheStore,
        product_service: IProductService,
        product_repo: Repository[Product],
        taxonomy_relation_repo: Repository[TaxonomyRelation],
    ) -> None:
        self.__cache_store = cache_store
        self.__product_service = product_service
        self.__product_repo = product_repo
        self.__taxonomy_relation_repo = taxonomy_relation_repo

    async def __get_tags(
        self, items: List[WalletRechargeItem]
    ) -> Dict[UniqueId, List[TagModel]]:
        """Fetch tags associated with the given wallet recharge products."""

        product_ids = {item.id for item in items}
        if not product_ids:
            return {}

        pipeline = [
            {
                "$match": {
                    TaxonomyRelation.F.DELETED: False,
                    TaxonomyRelation.F.CONTENT_TYPE: TaxonomyRelation.CT.PRODUCT,
                    TaxonomyRelation.F.CONTENT_ID: {"$in": list(product_ids)},
                    TaxonomyRelation.F.TAXONOMY_ID: UniqueId(Taxonomy.I.PRODUCT_TAG),
                }
            },
            {
                "$lookup": {
                    "from": TaxonomyTerm.__collection__,
                    "localField": TaxonomyRelation.F.TAXONOMY_TERM_ID,
                    "foreignField": TaxonomyTerm.F.ID,
                    "pipeline": [
                        {
                            "$match": {
                                TaxonomyTerm.F.DELETED: False,
                                TaxonomyTerm.F.IS_ACTIVE: True,
                            }
                        },
                        {
                            "$project": {
                                TaxonomyTerm.F.ID: 1,
                                TaxonomyTerm.F.NAME: 1,
                            }
                        },
                    ],
                    "as": "tag",
                }
            },
            {"$unwind": "$tag"},
            {
                "$group": {
                    "_id": f"${TaxonomyRelation.F.CONTENT_ID}",
                    "tags": {
                        "$addToSet": {
                            "id": f"$tag.{TaxonomyTerm.F.ID}",
                            "name": f"$tag.{TaxonomyTerm.F.NAME}",
                        }
                    },
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "productId": "$_id",
                    "tags": 1,
                }
            },
        ]
        _LOGGER.debug("Tag aggregation pipeline: %s", pipeline)

        cursor = self.__taxonomy_relation_repo.get_async_collection().aggregate(
            pipeline
        )
        tag_map: Dict[UniqueId, List[TagModel]] = {}
        async for doc in cursor:
            pid = UniqueId(doc["productId"])
            tag_map[pid] = [
                TagModel(
                    id=UniqueId(tag["id"]),
                    name=tag["name"],
                )
                for tag in doc.get("tags", [])
            ]

        return tag_map

    async def __get_taxes(
        self, query: WalletRechargesQuery, items: List[WalletRechargeItem]
    ) -> Dict[UniqueId, List[TaxModel]]:
        """Fetch tax items applicable to the given wallet recharge products."""

        product_ids = {item.id for item in items}
        if not product_ids:
            return {}

        result = await self.__product_service.get_taxes(
            country_id=query.country_id,
            product_ids=list(product_ids),
            bypass_cache=query.bypass_cache,
        )
        _LOGGER.debug("Fetched taxes for products: %s", result)

        tax_map: Dict[UniqueId, List[TaxModel]] = {}
        for product_id, taxes in result.items():
            tax_map[UniqueId(product_id)] = [
                TaxModel(
                    id=tax.id,
                    title=tax.title,
                    percentage=tax.percentage,
                )
                for tax in taxes
            ]

        return tax_map

    async def handle(self, query: WalletRechargesQuery) -> WalletRechargesResponse:
        _LOGGER.info("Handling WalletRechargesQuery: %s", query)

        try:
            cache_key = query.prepare_cache_key(self.__cache_store)
            if not query.bypass_cache:
                if cached := await self.__cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for WalletRechargesQuery: %s", cache_key)
                    return cached

            _LOGGER.debug("Cache miss for WalletRechargesQuery: %s", cache_key)

            now = datetime_now()
            pipeline = [
                {
                    "$match": {
                        Product.F.DELETED: False,
                        Product.F.IS_PUBLISHED: True,
                        Product.F.PUBLISHED_AT: {"$lte": now},
                        Product.F.VISIBILITY_ID: Visibility.PUBLIC.value,
                        Product.F.TYPE_ID: ProductType.DIGITAL_COINS.value,
                        "$or": [
                            {Product.F.COUNTRY_IDS: {"$size": 0}},
                            {Product.F.COUNTRY_IDS: query.country_id},
                        ],
                    }
                },
                {
                    "$addFields": {
                        "SortZeroLast": {
                            "$cond": [{"$eq": [f"${Product.F.SORTING_ORDER}", 0]}, 1, 0]
                        }
                    }
                },
                {"$sort": {"SortZeroLast": 1, Product.F.SORTING_ORDER: 1}},
                {"$limit": WALLET_RECHARGE_PRODUCTS_LIMIT},
                {
                    "$project": {
                        Product.F.ID: 1,
                        Product.F.TYPE_ID: 1,
                        Product.F.TITLE: 1,
                        Product.F.DESCRIPTION: 1,
                        Product.F.DIGITAL_COINS: 1,
                        Product.F.MARKED_PRICE: 1,
                        Product.F.SALE_PRICE: 1,
                        Product.F.ALLOW_OFFERS: 1,
                        Product.F.ALLOW_REFERRALS: 1,
                        Product.F.TAX_TYPE_ID: 1,
                    }
                },
                {
                    "$lookup": {
                        "from": ProductPrice.__collection__,
                        "localField": Product.F.ID,
                        "foreignField": ProductPrice.F.PRODUCT_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    ProductPrice.F.DELETED: False,
                                    ProductPrice.F.IS_ACTIVE: True,
                                    ProductPrice.F.VISIBILITY_ID: Visibility.PUBLIC.value,
                                    "$or": [
                                        {ProductPrice.F.COUNTRY_IDS: {"$size": 0}},
                                        {ProductPrice.F.COUNTRY_IDS: query.country_id},
                                    ],
                                    "$and": [
                                        {
                                            "$or": [
                                                {
                                                    ProductPrice.F.STARTED_AT: {
                                                        "$exists": False
                                                    }
                                                },
                                                {
                                                    ProductPrice.F.STARTED_AT: {
                                                        "$lte": now
                                                    }
                                                },
                                            ]
                                        },
                                        {
                                            "$or": [
                                                {
                                                    ProductPrice.F.EXPIRED_AT: {
                                                        "$exists": False
                                                    }
                                                },
                                                {
                                                    ProductPrice.F.EXPIRED_AT: {
                                                        "$gte": now
                                                    }
                                                },
                                            ]
                                        },
                                    ],
                                }
                            },
                            {"$sort": {ProductPrice.F.CREATED_AT: -1}},
                            {"$limit": 1},
                            {
                                "$project": {
                                    ProductPrice.F.ID: 1,
                                    ProductPrice.F.SALE_PRICE: 1,
                                    ProductPrice.F.ALLOW_OFFERS: 1,
                                    ProductPrice.F.ALLOW_REFERRALS: 1,
                                }
                            },
                        ],
                        "as": "Pricing",
                    }
                },
                {"$unwind": {"path": "$Pricing", "preserveNullAndEmptyArrays": True}},
            ]

            cursor = self.__product_repo.get_async_collection().aggregate(pipeline)
            items: List[WalletRechargeItem] = []
            async for doc in cursor:
                if not isinstance(doc, dict):
                    continue

                marked_price = doc.get(Product.F.MARKED_PRICE)
                sale_price = (
                    doc.get(Product.F.SALE_PRICE)
                    if doc.get(Product.F.SALE_PRICE) is not None
                    else marked_price
                )

                item = WalletRechargeItem(
                    id=doc.get(Product.F.ID),
                    type=parse_enum(ProductType, doc.get(Product.F.TYPE_ID)),
                    title=doc.get(Product.F.TITLE),
                    description=doc.get(Product.F.DESCRIPTION),
                    coins=doc.get(Product.F.DIGITAL_COINS, 0),
                    marked_price=marked_price,
                    sale_price=sale_price,
                    allow_coupons=doc.get(Product.F.ALLOW_OFFERS, False),
                    allow_referrals=doc.get(Product.F.ALLOW_REFERRALS, False),
                    tax_type=parse_enum(
                        enum_cls=TaxType,
                        val=doc.get(Product.F.TAX_TYPE_ID),
                        fallback=TaxType.INCLUDED,
                    ),
                )

                pricing = doc.get("Pricing")
                if pricing and isinstance(pricing, dict):
                    item.pricing_id = pricing.get(ProductPrice.F.ID)
                    item.allow_coupons = pricing.get(ProductPrice.F.ALLOW_OFFERS, False)
                    item.allow_referrals = pricing.get(
                        ProductPrice.F.ALLOW_REFERRALS, False
                    )
                    item.sale_price = pricing.get(
                        ProductPrice.F.SALE_PRICE, item.sale_price
                    )

                item.has_discount = item.marked_price > item.sale_price
                if item.has_discount:
                    item.discount_amount = item.marked_price - item.sale_price
                    item.discount_percentage = (
                        item.discount_amount / item.marked_price * 100
                    )

                item.show_taxes = item.tax_type == TaxType.EXCLUDED
                items.append(item)

            _LOGGER.debug("Fetched wallet recharge products: %s", items)
            if not items:
                response = WalletRechargesResponse(
                    country_id=query.country_id,
                    products=[],
                )
                cache_key.cache_time = 60
                await self.__cache_store.set_async(cache_key, response)
                return response

            tag_map, tax_map = await asyncio_gather(
                self.__get_tags(items),
                self.__get_taxes(query, items),
                return_exceptions=True,
            )

            if isinstance(tag_map, BaseException):
                raise tag_map

            if isinstance(tax_map, BaseException):
                raise tax_map

            for item in items:
                item.tag = next(iter(tag_map.get(item.id, [])), None)
                item.taxes = tax_map.get(item.id, [])

            response = WalletRechargesResponse(
                country_id=query.country_id,
                products=items,
            )

            await self.__cache_store.set_async(cache_key, response)
            return response

        except HTTPException:
            raise

        except Exception as ex:
            _LOGGER.exception("Error occurred while handling WalletRechargesQuery.")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An internal server error occurred. Please try again later.",
                    str(ex),
                ],
            )
