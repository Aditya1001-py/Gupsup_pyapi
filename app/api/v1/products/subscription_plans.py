from datetime import timedelta, timezone
from typing import List, Optional
from pydantic import Field, PrivateAttr
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_404_NOT_FOUND,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....core.cache import ICacheStore
from ....core.utils import parse_enum, datetime_now, DEFAULT_OFFSET
from ....core.base import UniqueId, BaseQueryHandler
from ....services.products import IProductService
from ....data.repository import Repository
from ....data.models.product import (
    Product,
    ProductPrice,
    ProductType,
    ProductPlan,
    ProductExtendedAttribute,
)
from ....data.models.enrollment import Enrollment
from ....schemas.context import UserContext
from ....schemas.queries import ByIdCacheableModel
from ....schemas.responses import BaseResponse
from ....schemas.enums import Visibility, TaxType, UnitPriceType

_LOGGER = getLogger(__name__)


class SubscriptionPlansQuery(ByIdCacheableModel):
    """Query for fetching template list with caching support."""

    __cache_key__ = f"{Product.__name__}:byid:{{0}}:plans:"

    country_id: UniqueId = Field(
        default=UniqueId("64d6c9118312cbbe140a8daf"),
        description="Unique identifier for the country.",
    )


class TaxItem(BaseResponse):
    """Represents a tax item with its details."""

    id: UniqueId = Field(..., description="Unique identifier for the tax item.")
    title: str = Field(..., description="Name of the tax item.")
    percentage: float = Field(
        ..., ge=0, le=100, description="Tax percentage applied to the item."
    )


class TrialOptionStage(BaseResponse):
    title: str = Field(..., description="Title for the trial option stage.")
    description: Optional[str] = Field(
        default=None, description="Description for the trial option stage."
    )
    amount: str = Field(..., description="Amount for the trial option stage.")
    amount_tag: Optional[str] = Field(
        default=None, description="Tag or label for the amount."
    )


class TrialConfirmDialogLabel(BaseResponse):
    key: str = Field(..., description="Key identifier for the dialog label.")
    value: str = Field(..., description="Text value for the dialog label.")


class TrialConfirmDialogOption(BaseResponse):
    title: str = Field(..., description="Title for the trial confirmation dialog.")
    description: Optional[str] = Field(
        default=None, description="Description for the trial confirmation dialog."
    )
    labels: List[TrialConfirmDialogLabel] = Field(
        default_factory=list, description="List of labels for the dialog."
    )


class TrialOption(BaseResponse):
    title: str = Field(..., description="Title for the trial option.")
    image_url: Optional[str] = Field(
        default=None, description="Image URL for the trial option."
    )
    stages: List[TrialOptionStage] = Field(
        default_factory=list, description="List of stages for the trial option."
    )
    linked_plan_id: UniqueId = Field(
        ..., description="Identifier for the linked plan after trial."
    )
    linked_pricing_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the linked pricing after trial."
    )
    mandate_text: Optional[str] = Field(
        default="Autopay as per UPI Mandate. Cancel anytime.",
        description="Mandate text for the trial option.",
    )
    confirm_dialog_enabled: bool = Field(
        default=False, description="Indicates if the confirm dialog is enabled."
    )
    confirm_dialog_option: Optional[TrialConfirmDialogOption] = Field(
        default=None, description="Options for the trial confirmation dialog."
    )


class PlanItem(BaseResponse):
    """Represents a subscription plan with pricing, discounts, and trial details."""

    _linked_plan_id: Optional[UniqueId] = PrivateAttr(None)

    id: UniqueId = Field(
        ..., description="Unique identifier for the subscription plan."
    )
    title: str = Field(..., description="Name of the subscription plan.")
    description: Optional[str] = Field(
        default=None, description="Additional details about the subscription plan."
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the associated pricing."
    )
    marked_price: int = Field(
        default=0, description="Original listed price of the plan."
    )
    sale_price: int = Field(default=0, description="Discounted sale price of the plan.")
    unit_price_detail: Optional[str] = Field(
        default=None, description="Information about unit pricing."
    )
    has_discount: bool = Field(
        default=False,
        description="Indicates whether the plan is available at a discount.",
    )
    discount_percentage: Optional[float] = Field(
        default=None, description="Percentage discount applied to the plan."
    )
    validity: Optional[int] = Field(
        default=None, description="Plan validity duration in days."
    )
    is_trial: bool = Field(
        default=False, description="Indicates whether the plan itself is a trial plan."
    )
    trial_option: Optional[TrialOption] = Field(
        default=None, description="Details of the trial option if applicable."
    )

    @property
    def linked_plan_id(self) -> Optional[UniqueId]:
        """Gets the linked plan ID if this is a trial plan."""
        return self._linked_plan_id

    @linked_plan_id.setter
    def linked_plan_id(self, value: UniqueId):
        """Sets the linked plan ID for this trial plan."""
        self._linked_plan_id = UniqueId(value)


class SubscriptionPlansResponse(BaseResponse):
    """Response model for subscription plans, including plan details, terms, and policies."""

    title: str = Field(
        default="Trusted by Parents, Loved by Kids - Go Premium!",
        description="Title displayed for premium subscription plans.",
    )
    description: str = Field(
        default="Enjoy safe, ad-free fun with Education activities KIDS can play on their own.",
        description="Description displayed for premium subscription plans.",
    )
    refund_url_text: Optional[str] = Field(
        default="Refund and Cancellation",
        description="Text displayed for the refund policy link.",
    )
    terms_text: Optional[str] = Field(
        default="Cancel anytime. Subscription auto-renews. Read more about",
        description="Brief description of the subscription terms and conditions.",
    )
    video_url: Optional[str] = Field(
        default=None,
        description="URL of the video displayed on the subscription plans screen.",
    )
    plans: List[PlanItem] = Field(
        default_factory=list, description="List of available subscription plans."
    )
    product_id: str = Field(..., description="Identifier of the associated product.")
    country_id: str = Field(
        ...,
        description="Identifier of the country where the subscription is available.",
    )


class SubscriptionPlansQueryHandler(BaseQueryHandler):

    def __init__(
        self,
        user_ctx: UserContext,
        cache_store: ICacheStore,
        product_service: IProductService,
        product_repo: Repository[Product],
        product_price_repo: Repository[ProductPrice],
        product_attr_repo: Repository[ProductExtendedAttribute],
    ) -> None:

        self._user_ctx = user_ctx
        self._cache_store = cache_store
        self._product_repo = product_repo
        self._product_price_repo = product_price_repo
        self._product_service = product_service
        self._product_attr_repo = product_attr_repo

    def _frequency_from_days(self, days: int) -> str:
        match days:
            case 1:
                return "Daily"
            case 7:
                return "Weekly"
            case 30:
                return "Monthly"
            case 60:
                return "Bi-Monthly"
            case 180:
                return "Half-Yearly"
            case 365:
                return "Yearly"
            case _:
                return f"Every {days} Days"

    async def handle(self, query: SubscriptionPlansQuery) -> SubscriptionPlansResponse:
        _LOGGER.info("Handling SubscriptionPlansQuery: %s", query)

        try:

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for SubscriptionPlansQuery: %s", cache_key)
                    return response

            attribute_keys = [
                ProductExtendedAttribute.Keys.SUBSCRIPTION_SCREEN_VIDEO_URL,
                ProductExtendedAttribute.Keys.SUBSCRIPTION_TRIAL_CONFIRM_DIALOG_ENABLED,
                ProductExtendedAttribute.Keys.PLAN_TRIAL_HEROIMAGE_URL,
            ]

            now = datetime_now()
            pipeline = [
                {
                    "$match": {
                        Product.F.ID: query.id,
                        Product.F.DELETED: False,
                        Product.F.IS_PUBLISHED: True,
                        Product.F.TYPE_ID: ProductType.SUBSCRIPTION.value,
                        Product.F.VISIBILITY_ID: Visibility.PUBLIC.value,
                        Product.F.PUBLISHED_AT: {"$lte": now},
                        "$or": [
                            {Product.F.COUNTRY_IDS: {"$size": 0}},
                            {Product.F.COUNTRY_IDS: query.country_id},
                        ],
                    }
                },
                {
                    "$project": {
                        Product.F.ID: 1,
                        Product.F.TITLE: 1,
                        Product.F.TAX_TYPE_ID: 1,
                        Product.F.PAYMENT_STARTED_AT: 1,
                        Product.F.PAYMENT_CLOSED_AT: 1,
                        Product.F.UNIT_PRICE_TYPE_ID: 1,
                    }
                },
                {
                    "$lookup": {
                        "from": ProductPlan.__collection__,
                        "localField": Product.F.ID,
                        "foreignField": ProductPlan.F.PRODUCT_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    ProductPlan.F.DELETED: False,
                                    ProductPlan.F.IS_PUBLISHED: True,
                                    ProductPlan.F.VISIBILITY_ID: Visibility.PUBLIC.value,
                                    "$and": [
                                        {
                                            "$or": [
                                                {
                                                    ProductPlan.F.PUBLISHED_AT: {
                                                        "$exists": False
                                                    }
                                                },
                                                {
                                                    ProductPlan.F.PUBLISHED_AT: {
                                                        "$lte": now
                                                    }
                                                },
                                            ]
                                        },
                                        {
                                            "$or": [
                                                {
                                                    ProductPlan.F.COUNTRY_IDS: {
                                                        "$size": 0
                                                    }
                                                },
                                                {
                                                    ProductPlan.F.COUNTRY_IDS: query.country_id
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
                                                    f"${ProductPlan.F.SORTING_ORDER}",
                                                    0,
                                                ]
                                            },
                                            float("inf"),  # push 0 to the end
                                            f"${ProductPlan.F.SORTING_ORDER}",
                                        ]
                                    }
                                }
                            },
                            {"$sort": {"sortKey": 1}},
                            {
                                "$project": {
                                    ProductPlan.F.ID: 1,
                                    ProductPlan.F.TITLE: 1,
                                    ProductPlan.F.DESCRIPTION: 1,
                                    ProductPlan.F.MARKED_PRICE: 1,
                                    ProductPlan.F.SALE_PRICE: 1,
                                    ProductPlan.F.VALIDITY: 1,
                                    ProductPlan.F.IS_TRIAL: 1,
                                    ProductPlan.F.LINKED_PLAN_ID: 1,
                                    ProductPlan.F.UNIT_PRICE_VALUE: 1,
                                    ProductPlan.F.PAYMENT_STARTED_AT: 1,
                                    ProductPlan.F.PAYMENT_CLOSED_AT: 1,
                                }
                            },
                        ],
                        "as": "plans",
                    }
                },
                {
                    "$lookup": {
                        "from": ProductExtendedAttribute.__collection__,
                        "localField": Product.F.ID,
                        "foreignField": ProductExtendedAttribute.F.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    ProductExtendedAttribute.F.KEY: {
                                        "$in": attribute_keys
                                    },
                                    ProductExtendedAttribute.F.IS_ACTIVE: True,
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                },
            ]

            if self._user_ctx.is_authenticated:
                pipeline.append(
                    {
                        "$lookup": {
                            "from": Enrollment.__collection__,
                            "localField": Product.F.ID,
                            "foreignField": Enrollment.F.PRODUCT_ID,
                            "pipeline": [
                                {
                                    "$match": {
                                        Enrollment.F.USER_ID: self._user_ctx.id,
                                        Enrollment.F.DELETED: False,
                                        Enrollment.F.IS_ACTIVE: True,
                                        Enrollment.F.IS_TRIAL: True,
                                    }
                                },
                                {
                                    "$project": {
                                        Enrollment.F.ID: 1,
                                    }
                                },
                            ],
                            "as": "enrollments",
                        }
                    }
                )

            _LOGGER.debug("Executing aggregation pipeline: %s", pipeline)
            cursor = self._product_repo.get_async_collection().aggregate(pipeline)
            result = next(iter(await cursor.to_list(None)), None)
            if not result or not isinstance(result, dict):
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail=f"Subscription product with Id: {query.id} not found",
                )

            tax_maps = await self._product_service.get_taxes(
                product_ids=[query.id],
                country_id=query.country_id,
                bypass_cache=query.bypass_cache,
            )
            unit_price_type = parse_enum(
                enum_cls=UnitPriceType,
                val=result.get(Product.F.UNIT_PRICE_TYPE_ID),
                fallback=UnitPriceType.DAY,
            )
            attributes = [
                self._product_attr_repo.to_entity(x)
                for x in result.get("attributes", [])
            ]
            plans: List[PlanItem] = []
            for it in result.get("plans", []):
                if not isinstance(it, dict):
                    continue

                model = PlanItem(
                    id=UniqueId(it.get(ProductPlan.F.ID)),
                    title=it.get(ProductPlan.F.TITLE),
                    description=it.get(ProductPlan.F.DESCRIPTION),
                    marked_price=it.get(ProductPlan.F.MARKED_PRICE),
                    sale_price=it.get(ProductPlan.F.SALE_PRICE, 0),
                    validity=it.get(ProductPlan.F.VALIDITY),
                    is_trial=it.get(ProductPlan.F.IS_TRIAL, False),
                    unit_price_detail=unit_price_type.format_price(
                        it.get(ProductPlan.F.UNIT_PRICE_VALUE)
                    ),
                )

                if model.is_trial:
                    model.linked_plan_id = it.get(ProductPlan.F.LINKED_PLAN_ID)

                plans.append(model)

            pipeline = [
                {
                    "$match": {
                        ProductPrice.F.PRODUCT_ID: query.id,
                        ProductPrice.F.DELETED: False,
                        ProductPrice.F.IS_ACTIVE: True,
                        ProductPrice.F.PLAN_ID: {"$in": [x.id for x in plans]},
                        "$and": [
                            {
                                "$or": [
                                    {ProductPrice.F.STARTED_AT: {"$exists": False}},
                                    {ProductPrice.F.STARTED_AT: {"$lte": now}},
                                ]
                            },
                            {
                                "$or": [
                                    {ProductPrice.F.EXPIRED_AT: {"$exists": False}},
                                    {ProductPrice.F.EXPIRED_AT: {"$gte": now}},
                                ]
                            },
                        ],
                        "$or": [
                            {ProductPrice.F.COUNTRY_IDS: {"$size": 0}},
                            {ProductPrice.F.COUNTRY_IDS: query.country_id},
                        ],
                    }
                },
                {"$sort": {ProductPrice.F.CREATED_AT: -1}},
                {
                    "$group": {
                        "_id": f"${ProductPrice.F.PLAN_ID}",  # Group by planId
                        "price": {"$first": "$$ROOT"},  # Take the first document
                    }
                },
                {
                    "$project": {
                        "_id": 1,
                        "priceData": {
                            "id": f"$price.{ProductPrice.F.ID}",
                            "salePrice": f"$price.{ProductPrice.F.SALE_PRICE}",
                            "unitPriceValue": f"$price.{ProductPrice.F.UNIT_PRICE_VALUE}",
                        },
                    }
                },
            ]

            _LOGGER.debug("Executing price aggregation pipeline: %s", pipeline)
            cursor = self._product_price_repo.get_async_collection().aggregate(pipeline)
            prices = {str(x["_id"]): x["priceData"] for x in await cursor.to_list(None)}
            _LOGGER.debug("Prices fetched for plans: %s", prices)

            tax_type = parse_enum(TaxType, result.get(Product.F.TAX_TYPE_ID))
            tax_percentage = sum(
                x.percentage for x in tax_maps.get(str(query.id)) or []
            )
            _LOGGER.debug(f"Tax Percentage: {tax_percentage}")

            for it in plans:
                if it.sale_price == 0:
                    it.sale_price = int(it.marked_price)

                if price := prices.get(str(it.id), None):
                    it.pricing_id = UniqueId(price["id"])
                    it.sale_price = price["salePrice"]
                    it.unit_price_detail = unit_price_type.format_price(
                        price["unitPriceValue"]
                    )

                if it.marked_price and it.marked_price > it.sale_price:
                    discount_amount = it.marked_price - it.sale_price
                    it.discount_percentage = round(
                        (discount_amount * 100) / it.marked_price, 2
                    )
                    it.has_discount = True

                if tax_type == TaxType.EXCLUDED:
                    tax_amount = (it.sale_price * tax_percentage) // 100
                    it.sale_price += tax_amount

            exclude_plan_ids = set()
            if not result.get("enrollments", []):
                trial_confirm_enabled = next(
                    (
                        x.boolean
                        for x in attributes
                        if x.key
                        == ProductExtendedAttribute.Keys.SUBSCRIPTION_TRIAL_CONFIRM_DIALOG_ENABLED
                    ),
                    False,
                )

                for it in [x for x in plans if x.is_trial]:
                    if not it.validity:
                        exclude_plan_ids.add(it.id)
                        continue

                    plan = next((x for x in plans if it.linked_plan_id == x.id), None)
                    if not plan or not plan.validity:
                        exclude_plan_ids.add(it.id)
                        continue

                    exclude_plan_ids.add(plan.id)
                    hero_image_url = next(
                        (
                            x.text
                            for x in attributes
                            if x.key
                            == ProductExtendedAttribute.Keys.PLAN_TRIAL_HEROIMAGE_URL
                            and x.external_id == it.id
                        ),
                        None,
                    )
                    frequency_label = self._frequency_from_days(plan.validity)
                    current_date = datetime_now(tz=timezone(DEFAULT_OFFSET))
                    subscription_start = current_date + timedelta(days=it.validity)
                    it.trial_option = TrialOption(
                        title=it.description,
                        image_url=hero_image_url,
                        stages=[
                            TrialOptionStage(
                                title=f"{it.validity} Day Trial",
                                description="Starting Today",
                                amount=f"₹ {it.sale_price/100:.2f}",
                                amount_tag=f"{it.validity} day trial",
                            ),
                            TrialOptionStage(
                                title=frequency_label,
                                description=f"From {subscription_start.strftime('%B %d, %Y')}",
                                amount=f"₹ {plan.sale_price/100:.2f}",
                                amount_tag=f"{frequency_label} auto recharge",
                            ),
                        ],
                        linked_plan_id=plan.id,
                        linked_pricing_id=plan.pricing_id,
                        mandate_text="Autopay as per UPI Mandate. Cancel anytime.",
                    )

                    if trial_confirm_enabled:
                        it.trial_option.confirm_dialog_enabled = True
                        it.trial_option.confirm_dialog_option = TrialConfirmDialogOption(
                            title=f"{it.validity} दिन के ट्रायल के बाद, ₹ {plan.sale_price/100:.2f} का रिचार्ज अपने आप हो जाएगा।",
                            labels=[
                                TrialConfirmDialogLabel(
                                    key="BabyLearn - ट्रायल",
                                    value=f"{current_date.strftime('%d %b %Y')} - {subscription_start.strftime('%d %b %Y')}",
                                ),
                                TrialConfirmDialogLabel(
                                    key="रिचार्ज डेट",
                                    value=subscription_start.strftime("%B %d, %Y"),
                                ),
                                TrialConfirmDialogLabel(
                                    key="रिचार्ज अमाउंट",
                                    value=f"₹ {plan.sale_price/100:.2f} {frequency_label.upper()}",
                                ),
                            ],
                        )

            else:
                exclude_plan_ids = set([x.id for x in plans if x.is_trial])

            if exclude_plan_ids:
                _LOGGER.warning(
                    "Could not find linked plans for trial plans: %s",
                    exclude_plan_ids,
                )
                plans = [x for x in plans if x.id not in exclude_plan_ids]

            response = SubscriptionPlansResponse(
                product_id=str(query.id),
                country_id=str(query.country_id),
                plans=plans,
                video_url=next(
                    (
                        x.text
                        for x in attributes
                        if x.key
                        == ProductExtendedAttribute.Keys.SUBSCRIPTION_SCREEN_VIDEO_URL
                    ),
                    None,
                ),
            )

            await self._cache_store.set_async(cache_key, response)
            return response

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception("An error occurred while retrieving product plans.")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=["An error occurred while retrieving product plans.", str(exc)],
            )
