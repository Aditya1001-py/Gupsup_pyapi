from bson import ObjectId
from pprint import pformat
from datetime import datetime, timedelta, timezone
from ....data.repository import Repository
from .commands import ValidateCartCommand, ValidateCartSubscriptionDetail
from .responses import (
    ValidateCartResponse,
    RazorpayCheckoutOption,
    RazorpayPrefillOption,
)
from ....core.base import BaseCommandHandler
from ....core.utils import GenericResult
from ....schemas.context import UserContext, RequestContext
from ....data.models.subscription import (
    Subscription,
    SubscriptionStatus,
    SubscriptionNote,
    SubscriptionManageType,
    SubscriptionExtendedAttribute,
)
from ....data.models.gateway import PaymentGatewayType
from ....data.models.product import (
    Product,
    ProductExtendedAttribute,
    ProductPlan,
    ProductPrice,
    ProductType,
    RazorpayPlanModel,
    AllowPaymentMethodModel,
    RazorpayPlanAddonItemModel,
)
from ....data.models.tax import TaxGroup, TaxItem
from ....helpers.razorpay import IRazorpay
from ....helpers.schemas.razorpay import (
    RazorpayCreateSubscription,
    RazorpaySubscriptionNote,
    RazorpaySubscriptionPaymentNote,
)
from ....schemas.enums import Visibility, UnitPriceType
from ....schemas.enums import BillingPeriod, TaxType, PaymentMethod
from ....services.products import IProductService
from ....core.utils import parse_enum, json_to_type
from ....core.logging import get_logger

_LOGGER = get_logger(__name__)


class ValidateCartCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        razorpay: IRazorpay,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        product_service: IProductService,
        product_repo: Repository[Product],
        product_plan_repo: Repository[ProductPlan],
        product_price_repo: Repository[ProductPrice],
        product_attr_repo: Repository[ProductExtendedAttribute],
        subscription_repo: Repository[Subscription],
        subscription_attr_repo: Repository[SubscriptionExtendedAttribute],
        subscription_note_repo: Repository[SubscriptionNote],
        tax_group_repo: Repository[TaxGroup],
    ) -> None:
        self._razorpay = razorpay
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._product_service = product_service
        self._product_repo = product_repo
        self._product_plan_repo = product_plan_repo
        self._product_price_repo = product_price_repo
        self._product_attr_repo = product_attr_repo
        self._subscription_repo = subscription_repo
        self._subscription_attr_repo = subscription_attr_repo
        self._subscription_note_repo = subscription_note_repo
        self._tax_group_repo = tax_group_repo

    def _get_billing_cycles_count(self, period: BillingPeriod) -> int:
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

    async def _validate_subscription(
        self, country_id: str, options: ValidateCartSubscriptionDetail
    ) -> GenericResult[ValidateCartResponse]:
        if not self._user_ctx.is_authenticated:
            return GenericResult.fail(
                ["User is not authenticated to validate the subscription."]
            )

        try:
            dtnow = datetime.now(timezone.utc)
            cursor = self._subscription_repo.get_async_collection().find(
                {
                    Subscription.Fields.USER_ID: self._user_ctx.id,
                    Subscription.Fields.DELETED: False,
                    Subscription.Fields.PRODUCT_ID: options.product_id,
                    Subscription.Fields.STATUS_ID: {
                        "$in": [
                            SubscriptionStatus.ACTIVE.value,
                            SubscriptionStatus.AUTHENTICATED.value,
                            SubscriptionStatus.PENDING.value,
                        ]
                    },
                }
            )

            entities = await cursor.to_list(None)
            if entities:
                return GenericResult.fail(
                    ["Subscription already exist with active state."]
                )

            plan_ids = [x for x in [options.plan_id, options.trial_plan_id] if x]
            pipeline = [
                {
                    "$match": {
                        Product.Fields.ID: options.product_id,
                        Product.Fields.DELETED: False,
                        Product.Fields.IS_PUBLISHED: True,
                        Product.Fields.TYPE_ID: ProductType.SUBSCRIPTION.value,
                        Product.Fields.VISIBILITY_ID: Visibility.PUBLIC.value,
                        Product.Fields.PUBLISHED_AT: {"$exists": True, "$lte": dtnow},
                        "$or": [
                            {Product.Fields.COUNTRY_IDS: {"$size": 0}},
                            {Product.Fields.COUNTRY_IDS: country_id},
                        ],
                    }
                },
                {
                    "$project": {
                        Product.Fields.ID: 1,
                        Product.Fields.TYPE_ID: 1,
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
                                    ProductPlan.Fields.ID: {"$in": plan_ids},
                                    ProductPlan.Fields.VISIBILITY_ID: {
                                        "$in": [
                                            Visibility.PUBLIC.value,
                                            Visibility.UNLISTED.value,
                                        ]
                                    },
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
                                                    ProductPlan.Fields.COUNTRY_IDS: country_id
                                                },
                                            ]
                                        },
                                    ],
                                }
                            }
                        ],
                        "as": "plans",
                    }
                },
            ]

            if options.pricing_id or options.trial_pricing_id:
                pricing_ids = [
                    x for x in [options.pricing_id, options.trial_pricing_id] if x
                ]
                pipeline.append(
                    {
                        "$lookup": {
                            "from": ProductPrice.__collection__,
                            "localField": Product.Fields.ID,
                            "foreignField": ProductPrice.Fields.PRODUCT_ID,
                            "pipeline": [
                                {
                                    "$match": {
                                        ProductPrice.Fields.DELETED: False,
                                        ProductPrice.Fields.IS_ACTIVE: True,
                                        ProductPrice.Fields.ID: {"$in": pricing_ids},
                                        ProductPrice.Fields.PLAN_ID: {"$in": plan_ids},
                                        "$and": [
                                            {
                                                "$or": [
                                                    {
                                                        ProductPrice.Fields.STARTED_AT: {
                                                            "$exists": False
                                                        }
                                                    },
                                                    {
                                                        ProductPrice.Fields.STARTED_AT: {
                                                            "$lte": dtnow
                                                        }
                                                    },
                                                ]
                                            },
                                            {
                                                "$or": [
                                                    {
                                                        ProductPrice.Fields.EXPIRED_AT: {
                                                            "$exists": False
                                                        }
                                                    },
                                                    {
                                                        ProductPrice.Fields.EXPIRED_AT: {
                                                            "$gte": dtnow
                                                        }
                                                    },
                                                ]
                                            },
                                        ],
                                    }
                                }
                            ],
                            "as": "prices",
                        }
                    }
                )

            pipeline.append(
                {
                    "$lookup": {
                        "from": ProductExtendedAttribute.__collection__,
                        "localField": Product.Fields.ID,
                        "foreignField": ProductExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    ProductExtendedAttribute.Fields.KEY: {
                                        "$in": [
                                            ProductExtendedAttribute.Keys.ALLOW_PAYMENT_METHODS,
                                            ProductExtendedAttribute.Keys.SUBSCRIPTION_MANAGE_TYPE_ID,
                                            ProductExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_PLAN,
                                            ProductExtendedAttribute.Keys.RAZORPAY_ADDON_ITEM,
                                        ]
                                    },
                                    ProductExtendedAttribute.Fields.IS_ACTIVE: True,
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                }
            )
            _LOGGER.debug("Product Pipeline:\n%s", pformat(pipeline))

            cursor = self._product_repo.get_async_collection().aggregate(pipeline)
            entity = next(iter(await cursor.to_list(None)), None)
            if not entity:
                return GenericResult.fail(
                    [f"No product found with the provided ID [{options.product_id}]."]
                )

            taxes_result = await self._product_service.get_taxes(
                product_id=options.product_id, country_id=country_id, bypass_cache=True
            )
            if not taxes_result.succeeded:
                return GenericResult.fail(
                    messages=[
                        f"Failed to get tax detail of product Id: {options.product_id}"
                    ].extend(taxes_result.messages or [])
                )

            applied_taxes = [TaxItem(**x.model_dump()) for x in taxes_result.data or []]
            tax_percentage = sum(x.percentage for x in applied_taxes)
            tax_type = parse_enum(TaxType, entity.get(Product.Fields.TAX_TYPE_ID))
            product_type = parse_enum(ProductType, entity.get(Product.Fields.TYPE_ID))

            plan_entities = [
                _it
                for x in entity.get("plans", [])
                if x and (_it := self._product_plan_repo.to_entity(x))
            ]
            price_entities = [
                _it
                for x in entity.get("prices", [])
                if x and (_it := self._product_price_repo.to_entity(x))
            ]
            for it in plan_entities:
                it.sale_price = it.sale_price or it.marked_price

                # Find matching price, if any
                price = next((x for x in price_entities if x.plan_id == it.id), None)

                # Validate plan pricing
                if it.id == options.plan_id and options.pricing_id and not price:
                    return GenericResult.fail(
                        [f"No pricing available with this ID [{options.pricing_id}]"]
                    )

                if (
                    it.id == options.trial_plan_id
                    and options.trial_pricing_id
                    and not price
                ):
                    return GenericResult.fail(
                        [
                            f"No pricing available with this ID [{options.trial_pricing_id}]"
                        ]
                    )

                # Update pricing details if price is found
                if price:
                    it.sale_price = price.sale_price
                    it.allow_offers = price.allow_offers if it.allow_offers else False
                    it.allow_referrals = (
                        price.allow_referrals if it.allow_referrals else False
                    )

                # Apply tax if excluded
                if tax_type == TaxType.EXCLUDED:
                    tax_amount = int((it.sale_price * tax_percentage) // 100)
                    it.sale_price += tax_amount

            plan_entity = next(
                (x for x in plan_entities if x.id == options.plan_id), None
            )
            if not plan_entity:
                return GenericResult.fail(
                    [f"No plan available with the provided ID [{options.plan_id}]"]
                )

            trial_plan_entity = next(
                (
                    x
                    for x in plan_entities
                    if x.id == options.trial_plan_id
                    and x.linked_plan_id == options.plan_id
                ),
                None,
            )
            if options.trial_plan_id and not trial_plan_entity:
                return GenericResult.fail(
                    [
                        f"Invalid plan combination. No matching trial plan found for Plan ID [{options.plan_id}] "
                        f"and Trial Plan ID [{options.trial_plan_id}]."
                    ]
                )
            _LOGGER.debug("Trail Plan Entity:%s", pformat(trial_plan_entity))

            subscription = Subscription(
                _id=str(ObjectId()),
                user_id=self._user_ctx.id,  # type: ignore
                country_id=country_id,
                product_type_id=product_type.value,
                product_id=options.product_id,
                plan_id=options.plan_id,
                pricing_id=options.pricing_id,
                billing_cycle_count=plan_entity.billing_cycle_count
                or self._get_billing_cycles_count(plan_entity.billing_period_id),  # type: ignore
                validity=plan_entity.validity,  # type: ignore
                buffer_validity=plan_entity.buffer_validity,
                has_trial=bool(options.trial_plan_id),
                trial_plan_id=options.trial_plan_id,
                trial_pricing_id=options.trial_pricing_id,
                tax_type_id=tax_type.value,
                applied_taxes=applied_taxes,
                created_by=self._user_ctx.id,  # type: ignore
            )
            subscription.remaining_count = subscription.billing_cycle_count
            product_attributes = [
                attr
                for it in entity.get("attributes", [])
                if (attr := self._product_attr_repo.to_entity(it)) is not None
            ]

            manage_type_attr = next(
                (
                    x
                    for x in product_attributes
                    if x.key
                    == ProductExtendedAttribute.Keys.SUBSCRIPTION_MANAGE_TYPE_ID
                ),
                None,
            )

            subscription.manage_type = parse_enum(
                SubscriptionManageType,
                getattr(
                    manage_type_attr or {},
                    "integer",
                    SubscriptionManageType.GATEWAY.value,
                ),
                SubscriptionManageType.GATEWAY,
            )

            if subscription.manage_type != SubscriptionManageType.GATEWAY:
                return GenericResult.fail(
                    ["Only gateway-managed subscriptions are supported at the moment."]
                )

            active_gateway = await self._razorpay.get_active_gateway()
            rzp_plan, rzp_plan_attr = next(
                (
                    (plan, attr)
                    for attr in product_attributes
                    if attr.key
                    == ProductExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_PLAN
                    and attr.external_id == (options.pricing_id or options.plan_id)
                    and attr.json_val
                    and (
                        plan := json_to_type(RazorpayPlanModel, attr.json_val)
                    ).gateway_ids
                    and active_gateway.id in plan.gateway_ids
                ),
                (None, None),
            )

            if not rzp_plan or not rzp_plan_attr:
                return GenericResult.fail(
                    [
                        f"No Razorpay plan found for the given plan ID: {options.plan_id}."
                    ]
                )

            expected_plan_amount = rzp_plan.amount * subscription.plan_quantity
            actual_plan_amount = (
                plan_entity.sale_price or 0
            ) * subscription.plan_quantity
            if expected_plan_amount != actual_plan_amount:
                return GenericResult.fail(
                    [
                        f"Plan amount mismatch for plan ID '{options.plan_id}': "
                        f"Expected {expected_plan_amount}, Got {actual_plan_amount}."
                    ]
                )

            subscription.gateway_id = active_gateway.id
            subscription_attributes = [
                SubscriptionExtendedAttribute(
                    _id=str(ObjectId()),
                    key=SubscriptionExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_PLAN_ATTRIBUTE_ID,
                    text=rzp_plan_attr.id,
                    entity_id=subscription.id,  # type: ignore
                    is_readonly=True,
                )
            ]

            rzp_subscrition_options = RazorpayCreateSubscription(
                plan_id=rzp_plan.plan_id,
                total_count=subscription.billing_cycle_count,
                quantity=subscription.plan_quantity,
                notes=RazorpaySubscriptionNote(
                    gateway_id=active_gateway.id,  # type: ignore
                    user_id=self._user_ctx.id,
                    registered_phone_number=self._user_ctx.get_phone_number(),
                    registered_email_id=self._user_ctx.email_id,
                    plan_id=options.plan_id,
                    product_id=options.product_id,
                    subscription_id=subscription.id,  # type: ignore
                    pricing_id=options.pricing_id,
                    trial_plan_id=options.trial_plan_id,
                    trial_pricing_id=options.trial_pricing_id,
                ),
            )

            if subscription.has_trial and trial_plan_entity:
                subscription.trial_validity = trial_plan_entity.validity
                subscription.started_at = dtnow + timedelta(
                    days=subscription.trial_validity or 0
                )
                rzp_addon_item, rzp_addon_item_attr = next(
                    (
                        (item, attr)
                        for attr in product_attributes
                        if attr.key == ProductExtendedAttribute.Keys.RAZORPAY_ADDON_ITEM
                        and attr.external_id
                        == (options.trial_pricing_id or options.trial_plan_id)
                        and attr.json_val
                        and (
                            item := json_to_type(
                                RazorpayPlanAddonItemModel, attr.json_val
                            )
                        ).gateway_ids
                        and active_gateway.id in item.gateway_ids
                    ),
                    (None, None),
                )

                actual_plan_amount = (
                    trial_plan_entity.sale_price or 0  # type: ignore
                ) * subscription.plan_quantity
                if (
                    rzp_addon_item
                    and rzp_addon_item.amount * rzp_addon_item.quantity
                    == actual_plan_amount
                ):
                    subscription.has_auth_payment = True
                    subscription_attributes.append(
                        SubscriptionExtendedAttribute(
                            _id=str(ObjectId()),
                            key=SubscriptionExtendedAttribute.Keys.RAZORPAY_ADDON_ITEM_ATTRIBUTE_ID,
                            text=rzp_addon_item_attr.id,  # type: ignore
                            entity_id=subscription.id,  # type: ignore
                            is_readonly=True,
                        )
                    )
                    rzp_subscrition_options.add_addon(
                        item_id=rzp_addon_item.item_id, quantity=rzp_addon_item.quantity
                    )
                elif actual_plan_amount > 0:
                    subscription.has_auth_payment = True
                    rzp_subscrition_options.add_addon(
                        name=trial_plan_entity.title, amount=actual_plan_amount
                    )

            if not subscription.has_auth_payment and not subscription.started_at:
                subscription.has_auth_payment = True

            rzp_subscrition_options.start_at = subscription.started_at
            rzp_subscrition_options.notes.has_auth_payment = (  # type: ignore
                subscription.has_auth_payment
            )

            rzp_subscription_result = await self._razorpay.create_subscription(
                model=rzp_subscrition_options, gateway=active_gateway
            )
            if (
                not rzp_subscription_result.succeeded
                or rzp_subscription_result.data is None
            ):
                return GenericResult.fail(
                    messages=["Unable to create Razorpay subscription."].extend(
                        rzp_subscription_result.messages or []
                    )
                )

            _, rzp_subscription = rzp_subscription_result.data
            subscription_attributes.append(
                SubscriptionExtendedAttribute(
                    _id=str(ObjectId()),
                    key=SubscriptionExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_ID,
                    entity_id=subscription.id,  # type: ignore
                    text=rzp_subscription.get("id"),
                    is_readonly=True,
                )
            )

            subscription_notes = [
                SubscriptionNote(
                    _id=str(ObjectId()),
                    subscription_id=subscription.id,  # type: ignore
                    subscription_status_id=subscription.status_id,
                    title="Subscription Created",
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=self._user_ctx.id,  # type: ignore
                )
            ]

            await self._subscription_repo.insert_async(subscription)
            await self._subscription_attr_repo.insert_bulk_async(
                subscription_attributes
            )
            await self._subscription_note_repo.insert_bulk_async(subscription_notes)
            payment_method_models = [
                json_to_type(AllowPaymentMethodModel, x.json_val)
                for x in product_attributes
                if x.key == ProductExtendedAttribute.Keys.ALLOW_PAYMENT_METHODS
                and x.json_val
            ]
            payment_method_models.sort(key=lambda m: (m.order == 0, m.order))
            payment_method = (
                payment_method_models[0].method
                if payment_method_models
                else PaymentMethod.UPI
            )
            payment_notes = RazorpaySubscriptionPaymentNote(
                **rzp_subscrition_options.notes.model_dump()  # type: ignore
            )
            payment_notes.is_auth_payment = True

            return GenericResult(
                succeeded=True,
                data=ValidateCartResponse(
                    gateway_id=active_gateway.id,  # type: ignore
                    gateway_type=PaymentGatewayType.RAZORPAY,
                    razorpay_options=RazorpayCheckoutOption(
                        key=active_gateway.api_key,
                        description=plan_entity.title,
                        subscription_id=rzp_subscription.get("id"),
                        prefill=RazorpayPrefillOption(
                            email=self._user_ctx.email_id,
                            # method=payment_method.to_rzp(),
                            contact=self._user_ctx.get_phone_number(),
                        ),
                        notes=payment_notes.to_rzp_notes(),
                    ),
                ),
            )

        except Exception as e:
            _LOGGER.exception(
                "An error occurred while validating subscription",
                extra={
                    "user_id": self._user_ctx.id,
                    "country_id": country_id,
                    "product_id": options.product_id,
                    "plan_id": options.plan_id,
                    "pricing_id": options.pricing_id,
                    "trial_plan_id": options.trial_plan_id,
                    "trial_pricing_id": options.trial_pricing_id,
                },
            )
            return GenericResult.fail(
                ["An error occurred while validating subscription.", str(e)]
            )

    async def handle(
        self, command: ValidateCartCommand
    ) -> GenericResult[ValidateCartResponse]:
        if command.cart_type == UnitPriceType.PRODUCTS:
            return GenericResult.fail(
                ["Cart validation for product type is not supported."]
            )

        if not command.subscription_detail:
            return GenericResult.fail(
                ["Subscription details are missing for validation."]
            )

        return await self._validate_subscription(
            country_id=command.country_id, options=command.subscription_detail
        )
