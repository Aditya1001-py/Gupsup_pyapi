from typing import List
from pprint import pformat
from abc import ABC, abstractmethod

from ..core.base import UniqueId
from ..data.repository import Repository
from ..core.utils import GenericResult
from ..data.models.product import Product, ProductTax
from ..data.models.tax import Tax, TaxGroup
from ..core.logging import get_logger
from ..core.cache import CacheKey, ICacheStore
from .schemas.products import ProductTaxItem


_LOGGER = get_logger(__name__)


class IProductService(ABC):
    """
    Interface for product-related operations such as tax retrieval.
    """

    @abstractmethod
    async def get_taxes(
        self, product_id: str, country_id: str, bypass_cache: bool = False
    ) -> GenericResult[List[ProductTaxItem]]:
        """
        Retrieve applicable taxes for a given product and country.

        Args:
          product_id (str): Unique identifier of the product.
          country_id (str): Country ID where taxes are to be calculated.

        Returns:
          GenericResult containing a list of ProductTaxItem.
        """
        raise NotImplementedError()


class ProductService(IProductService):
    def __init__(
        self,
        cache_store: ICacheStore,
        product_tax_repo: Repository[ProductTax],
    ) -> None:
        self._cache_store = cache_store
        self._product_tax_repo = product_tax_repo

    async def get_taxes(
        self,
        product_ids: List[UniqueId],
        country_id: UniqueId,
        bypass_cache: bool = False
    ) -> GenericResult[List[ProductTaxItem]]:

        try:
            _LOGGER.debug(
                "Initiating tax lookup for product. Filters: %s",
                pformat(
                    {
                        "ProductIds": product_ids,
                        "CountryId": country_id,
                        "BypassCache": bypass_cache,
                    }
                ),
            )

            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{Product.__name__}:byid:{{0}}:taxes:{{1}}",
                    prefixes=[
                        f"{Product.__name__}:byid:",
                        f"{Product.__name__}:byid:{{0}}:",
                        f"{Product.__name__}:byid:{{0}}:taxes:",
                    ],
                ),
                product_ids,
                country_id,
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
                        ProductTax.Fields.DELETED: False,
                        ProductTax.Fields.IS_ACTIVE: True,
                        ProductTax.Fields.PRODUCT_ID: product_ids,
                        ProductTax.Fields.COUNTRY_ID: country_id,
                    }
                },
                {
                    "$lookup": {
                        "from": TaxGroup.__collection__,
                        "localField": ProductTax.Fields.TAX_GROUP_ID,
                        "foreignField": TaxGroup.Fields.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    TaxGroup.Fields.IS_ACTIVE: True,
                                    TaxGroup.Fields.DELETED: False,
                                }
                            },
                            {
                                "$project": {
                                    TaxGroup.Fields.ID: 1,
                                    TaxGroup.Fields.TAX_IDS: 1,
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
                                                f"${ProductTax.Fields.TAX_ID}",
                                                False,
                                            ]
                                        },
                                        [f"${ProductTax.Fields.TAX_ID}"],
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
                                                {
                                                    "$ifNull": [
                                                        f"$$this.{TaxGroup.Fields.TAX_IDS}",
                                                        [],
                                                    ]
                                                },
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
                        "foreignField": Tax.Fields.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    Tax.Fields.DELETED: False,
                                    Tax.Fields.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    Tax.Fields.ID: 1,
                                    Tax.Fields.TITLE: 1,
                                    Tax.Fields.PERCENTAGE: 1,
                                    Tax.Fields.DESCRIPTION: 1,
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
                        "id": f"$taxDetail.{Tax.Fields.ID}",
                        "title": f"$taxDetail.{Tax.Fields.TITLE}",
                        "percentage": f"$taxDetail.{Tax.Fields.PERCENTAGE}",
                        "description": f"$taxDetail.{Tax.Fields.DESCRIPTION}",
                    }
                },
            ]
            _LOGGER.debug(
                "Cache miss or bypassed. Running aggregation pipeline: %s",
                pformat(pipeline),
            )

            cursor = self._product_tax_repo.get_async_collection().aggregate(pipeline)
            entities = await cursor.to_list(None)
            _LOGGER.info(
                "Aggregation completed. %d tax record(s) found.", len(entities)
            )

            taxes = [
                ProductTaxItem(
                    id=it.get("id"),
                    title=it.get("title"),
                    percentage=it.get("percentage"),
                    description=it.get("description"),
                )
                for it in entities
            ]

            await self._cache_store.set_async(cache_key, taxes)
            _LOGGER.debug("Tax data cached successfully. [Key: %s]", cache_key)

            return GenericResult(succeeded=True, data=taxes)
        except Exception as e:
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
            return GenericResult.fail(
                [
                    "An error occurred while retrieving tax information. Please try again.",
                    str(e),
                ]
            )
