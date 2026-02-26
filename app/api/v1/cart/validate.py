from enum import Enum
from datetime import timedelta
from typing import Dict, List, Optional
from fastapi import HTTPException
from logging import getLogger
from pydantic import Field, model_validator
from starlette.status import (
    HTTP_404_NOT_FOUND,
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....schemas.enums import TaxType, Visibility
from ....schemas.commands import BaseCommand
from ....schemas.responses import BaseResponse
from ....schemas.base import CampaignTrackingModel
from ....schemas.context import UserContext, RequestContext
from ....core.base import UniqueId, BaseCommandHandler
from ....core.utils import datetime_now, parse_enum
from ....core.config import AppConfig
from ....data.repository import Repository
from ....data.models.product import (
    ProductType,
    ProductExtendedAttribute,
    RazorpayPlan,
    RazorpayPlanAddonItem,
)
from ....data.models.base import ExtendedAttributeType
from ....data.models.gateway import PaymentGatewayType
from ....data.models.tax import TaxItem
from ....data.models.subscription import (
    Subscription,
    SubscriptionStatus,
    SubscriptionManageType,
    SubscriptionEvent,
    SubscriptionEventType,
    SubscriptionExtendedAttribute,
)
from ....services.locker import ILockerService
from ....services.products import (
    IProductService,
    ValidateProductRequest,
    ProductValidationError,
)
from ....helpers.razorpay import IRazorpay, RazorpayError
from ....helpers.models.razorpay import (
    RazorpayCreateSubscription,
    RazorpaySubscriptionNote,
    RazorpaySubscriptionPaymentNote,
)

_LOGGER = getLogger(__name__)


class ValiationType(Enum):
    """
    Enum representing different types of cart validation.

    Attributes:
        SUBSCRIPTION (int): Validation for subscription-based products (value=100).
        PRODUCTS (int): Validation for regular products (value=101).
    """

    SUBSCRIPTION = 100
    PRODUCTS = 101


class SubscriptionTrialOption(BaseCommand):
    """Trial options for a subscription."""

    plan_id: UniqueId = Field(
        ..., description="Unique identifier of the subscription plan for trial."
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the pricing option for trial."
    )


class SubscriptionInfo(BaseCommand):
    """Information about a subscription to be validated."""

    plan_id: UniqueId = Field(
        ..., description="Unique identifier of the subscription plan."
    )
    product_id: UniqueId = Field(..., description="Unique identifier of the product.")
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the pricing option."
    )
    is_trial: bool = Field(
        default=False, description="Indicates if the subscription is a trial."
    )
    trial_option: Optional[SubscriptionTrialOption] = Field(
        default=None, description="Trial options for the subscription."
    )


class ProductInfo(BaseCommand):
    """Information about a product to be validated."""

    id: UniqueId = Field(..., description="Unique identifier of the product.")
    type: ProductType = Field(
        ..., description="Type of the product (e.g., subscription, one-time)."
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the pricing option."
    )


class ValidateCartCommand(BaseCommand):
    """Command to validate the contents of a shopping cart."""

    type: ValiationType = Field(
        ..., description="Type of validation to perform (subscription or products)."
    )
    country_id: UniqueId = Field(
        default=UniqueId("64d6c9118312cbbe140a8daf"),
        description="Unique identifier for the country.",
    )
    subscription: Optional[SubscriptionInfo] = Field(
        default=None, description="Details of the subscription to validate."
    )
    products: Optional[List[ProductInfo]] = Field(
        default=None, description="List of products to validate."
    )
    campaign: Optional[CampaignTrackingModel] = Field(
        default=None, description="Campaign tracking information."
    )

    @model_validator(mode="after")
    def validate_command(self):
        """
        Validates the command based on the type of validation requested.
        - For SUBSCRIPTION type, subscription details must be provided.
        - For PRODUCTS type, at least one product must be provided.
        """

        if self.type == ValiationType.SUBSCRIPTION:
            if not self.subscription:
                raise ValueError(
                    "Subscription details are required for SUBSCRIPTION type"
                )

        if self.type == ValiationType.PRODUCTS:
            if not self.products or len(self.products) == 0:
                raise ValueError("At least one product is required for PRODUCTS type")

        return self


class RazorpayPrefillOption(BaseResponse):
    """Prefill information for Razorpay payment form."""

    contact: Optional[str] = Field(
        default=None, description="The contact number to prefill in the payment form."
    )
    email: Optional[str] = Field(
        default=None, description="The email address to prefill in the payment form."
    )
    method: Optional[str] = Field(
        default=None, description="The payment method to prefill."
    )


class RazorpayThemeOption(BaseResponse):
    """Theme settings for Razorpay payment form."""

    hide_topbar: bool = Field(
        default=False,
        alias="hide_topbar",
        description="Flag to hide the top bar on the payment form.",
    )
    color: Optional[str] = Field(
        default=None, description="Theme color of the payment form."
    )
    backdrop_color: Optional[str] = Field(
        default=None,
        alias="backdrop_color",
        description="Backdrop color of the payment modal.",
    )


class RazorpayModalOption(BaseResponse):
    """Modal settings for Razorpay payment."""

    backdropclose: bool = Field(
        default=False,
        description="Allow closing the modal by clicking on the backdrop.",
    )
    escape: bool = Field(
        default=False, description="Allow closing the modal using the escape key."
    )
    handleback: bool = Field(
        default=True, description="Handle the browser back button within the modal."
    )
    confirm_close: bool = Field(
        default=False,
        alias="confirm_close",
        description="Prompt the user for confirmation before closing the modal.",
    )
    animation: bool = Field(default=True, description="Enable animation in the modal.")


class RazorpayReadonlyOption(BaseResponse):
    """Readonly settings for Razorpay payment form."""

    contact: bool = Field(default=True, description="Make the contact field readonly.")
    email: bool = Field(default=True, description="Make the email field readonly.")
    name: bool = Field(default=True, description="Make the name field readonly.")


class RazorpayHiddenOption(BaseResponse):
    """Hidden settings for Razorpay payment form."""

    contact: bool = Field(default=True, description="Hide the contact field.")
    email: bool = Field(default=True, description="Hide the email field.")


class RazorpayRetryOption(BaseResponse):
    """Retry settings for Razorpay payment."""

    enabled: bool = Field(
        default=True, description="Enable retry option for the payment."
    )
    max_count: int = Field(
        default=5, alias="max_count", description="Maximum number of retries allowed."
    )


class RazorpayConfigDisplayOption(BaseResponse):
    """Configuration for display settings."""

    language: str = Field(
        default="en", description="Language setting for the payment display."
    )


class RazorpayConfigOption(BaseResponse):
    """Additional configuration settings for Razorpay payment."""

    display: RazorpayConfigDisplayOption = Field(
        default_factory=RazorpayConfigDisplayOption,
        description="Configuration for display settings.",
    )


class RazorpayCheckoutOption(BaseResponse):
    """Razorpay checkout options for initiating a payment."""

    key: str = Field(..., description="The Razorpay API key.")
    amount: Optional[int] = Field(
        default=None, description="The payment amount in smallest currency unit."
    )
    currency: str = Field(default="INR", description="The currency for the payment.")
    name: str = Field(
        default="Baby Learn", description="The merchant or business name."
    )
    description: Optional[str] = Field(
        default=None, description="Description of the payment."
    )
    image: Optional[str] = Field(
        default="https://drawfixpub.b-cdn.net/logos/drawfix-logo-128x128-tiny.png",
        description="URL of the image to display in the payment form.",
    )
    order_id: Optional[str] = Field(
        default=None,
        alias="order_id",
        description="The order ID associated with the payment.",
    )
    prefill: RazorpayPrefillOption = Field(
        default_factory=RazorpayPrefillOption,
        description="Prefill information for the payment form.",
    )
    notes: Dict[str, str] = Field(
        default_factory=dict, description="Custom notes for the payment."
    )
    show_coupons: bool = Field(
        default=False,
        alias="show_coupons",
        description="Determines whether to show the coupons to customer on the checkout.",
    )
    theme: RazorpayThemeOption = Field(
        default_factory=RazorpayThemeOption,
        description="Theme settings for the payment form.",
    )
    modal: RazorpayModalOption = Field(
        default_factory=RazorpayModalOption,
        description="Modal settings for the payment.",
    )
    subscription_id: Optional[str] = Field(
        default=None,
        alias="subscription_id",
        description="Subscription ID for recurring payments.",
    )
    subscription_card_change: bool = Field(
        default=False,
        alias="subscription_card_change",
        description="Flag to allow card change during subscription.",
    )
    recurring: bool = Field(
        default=False, description="Flag for recurring payment setup."
    )
    callback_url: Optional[str] = Field(
        default=None, alias="callback_url", description="Callback URL for the payment."
    )
    redirect: bool = Field(
        default=False, description="Flag to enable redirect after payment."
    )
    customer_id: Optional[str] = Field(
        default=None, alias="customer_id", description="Customer ID for the payment."
    )
    remember_customer: bool = Field(
        default=False,
        alias="remember_customer",
        description="Flag to remember customer details.",
    )
    timeout: int = Field(
        default=1200, description="Timeout duration for the payment form in seconds."
    )
    readonly: RazorpayReadonlyOption = Field(
        default_factory=RazorpayReadonlyOption,
        description="Readonly settings for the payment form.",
    )
    hidden: RazorpayHiddenOption = Field(
        default_factory=RazorpayHiddenOption,
        description="Hidden settings for the payment form.",
    )
    send_sms_hash: bool = Field(
        default=True,
        alias="send_sms_hash",
        description="Flag to enable sending SMS hash for UPI payments.",
    )
    allow_rotation: bool = Field(
        default=False,
        alias="allow_rotation",
        description="Flag to allow screen rotation during payment.",
    )
    retry: RazorpayRetryOption = Field(
        default_factory=RazorpayRetryOption,
        description="Retry settings for the payment.",
    )
    config: RazorpayConfigOption = Field(
        default_factory=RazorpayConfigOption,
        description="Additional configuration settings for the payment.",
    )


class ValidateCartResponse(BaseResponse):
    """Response after validating the shopping cart."""

    gateway_id: UniqueId = Field(
        ..., description="Unique identifier of the selected payment gateway."
    )
    gateway_type: PaymentGatewayType = Field(
        ..., description="Type of the payment gateway."
    )
    razorpay_option: Optional[RazorpayCheckoutOption] = Field(
        default=None, description="Razorpay-specific payment options, if applicable."
    )


class ValidateCartCommandHandler(BaseCommandHandler):
    """Handler to process cart validation commands."""

    def __init__(
        self,
        razorpay: IRazorpay,
        user_ctx: UserContext,
        app_config: AppConfig,
        locker: ILockerService,
        request_ctx: RequestContext,
        product_service: IProductService,
        subscription_repo: Repository[Subscription],
        subscription_event_repo: Repository[SubscriptionEvent],
        subscription_attr_repo: Repository[SubscriptionExtendedAttribute],
    ) -> None:

        self._razorpay = razorpay
        self._app_config = app_config
        self._locker = locker
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._product_service = product_service
        self._subscription_repo = subscription_repo
        self._subscription_event_repo = subscription_event_repo
        self._subscription_attr_repo = subscription_attr_repo

    async def _handle_subscription(
        self, command: ValidateCartCommand
    ) -> ValidateCartResponse:
        """Handles subscription validation logic."""

        _LOGGER.info("Handling subscription validation: %s", command.subscription)

        now = datetime_now()
        lock_key = ":".join(
            [
                Subscription.__name__,
                str(self._user_ctx.id),
                str(command.subscription.product_id),
                (
                    str(command.subscription.trial_option.plan_id)
                    if command.subscription.is_trial
                    and command.subscription.trial_option
                    else str(command.subscription.plan_id)
                ),
                "processing",
            ]
        )

        async with await self._locker.acquire(lock_key, expire_secs=30):
            try:
                cursor = self._subscription_repo.get_async_collection().find(
                    {
                        Subscription.F.DELETED: False,
                        Subscription.F.USER_ID: self._user_ctx.id,
                        Subscription.F.PLAN_ID: command.subscription.plan_id,
                        Subscription.F.PRODUCT_ID: command.subscription.product_id,
                        Subscription.F.STATUS_ID: {
                            "$in": [
                                SubscriptionStatus.ACTIVE.value,
                                SubscriptionStatus.PENDING.value,
                                SubscriptionStatus.AUTHENTICATED.value,
                            ]
                        },
                    },
                    {Subscription.F.ID: 1},
                )
                if await cursor.to_list(length=1):
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=[
                            "An active subscription already exists for the given plan and product."
                        ],
                    )

                request_items = [
                    ValidateProductRequest(
                        id=command.subscription.product_id,
                        plan_id=command.subscription.plan_id,
                        pricing_id=command.subscription.pricing_id,
                    )
                ]
                if command.subscription.is_trial and command.subscription.trial_option:
                    request_items.append(
                        ValidateProductRequest(
                            id=command.subscription.product_id,
                            plan_id=command.subscription.trial_option.plan_id,
                            pricing_id=command.subscription.trial_option.pricing_id,
                        )
                    )

                result = await self._product_service.validate_async(
                    country_id=command.country_id,
                    products=request_items,
                    attribute_keys=[
                        ProductExtendedAttribute.Keys.ALLOW_PAYMENT_METHOD,
                        ProductExtendedAttribute.Keys.SUBSCRIPTION_MANAGE_TYPE_ID,
                        ProductExtendedAttribute.Keys.RAZORPAY_ADDON_ITEM,
                        ProductExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_PLAN,
                    ],
                )
                validated_products = result.get(str(command.subscription.product_id))
                if not validated_products or len(validated_products) == 0:
                    raise HTTPException(
                        status_code=HTTP_404_NOT_FOUND,
                        detail=["Product not found for the given subscription."],
                    )

                product_taxes = (
                    await self._product_service.get_taxes(
                        bypass_cache=True,
                        country_id=command.country_id,
                        product_ids=[command.subscription.product_id],
                    )
                ).get(str(command.subscription.product_id), [])
                applied_taxes = [TaxItem(**x.model_dump()) for x in product_taxes]
                tax_percentage = sum([x.percentage for x in applied_taxes])
                _LOGGER.debug(
                    "Applicable taxes for product %s: %s (%.2f%%)",
                    command.subscription.product_id,
                    applied_taxes,
                    tax_percentage,
                )

                subscription_plan = next(
                    (
                        x
                        for x in validated_products
                        if x.plan_id == command.subscription.plan_id
                    ),
                    None,
                )
                if not subscription_plan:
                    raise HTTPException(
                        status_code=HTTP_404_NOT_FOUND,
                        detail=["Subscription plan not found for the given product."],
                    )

                if subscription_plan.type != ProductType.SUBSCRIPTION:
                    _LOGGER.error(
                        "Invalid product type for subscription: %s | ProductId: %s",
                        subscription_plan.type,
                        subscription_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=["The product is not a subscription type."],
                    )

                if subscription_plan.validity_days <= 0:
                    _LOGGER.error(
                        "Invalid subscription plan validity: %s days for PlanId: %s | ProductId: %s",
                        subscription_plan.validity_days,
                        subscription_plan.plan_id,
                        subscription_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=[
                            "Invalid subscription plan with non-positive validity."
                        ],
                    )

                if subscription_plan.tax_type == TaxType.EXCLUDED:
                    subscription_plan.sale_price += int(
                        (subscription_plan.sale_price * tax_percentage) // 100
                    )

                _LOGGER.debug("Subscription plan validated: %s", subscription_plan)

                order_plan = (
                    next(
                        (
                            x
                            for x in validated_products
                            if x.plan_id == command.subscription.trial_option.plan_id
                        ),
                        None,
                    )
                    if command.subscription.is_trial
                    and command.subscription.trial_option
                    else subscription_plan.model_copy(deep=True)
                )
                if not order_plan:
                    raise HTTPException(
                        status_code=HTTP_404_NOT_FOUND,
                        detail=["Order plan not found for the given product."],
                    )

                if order_plan.type != ProductType.SUBSCRIPTION:
                    _LOGGER.error(
                        "Invalid product type for order plan: %s | ProductId: %s",
                        order_plan.type,
                        order_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=["The product is not a subscription type."],
                    )

                if order_plan.validity_days <= 0:
                    _LOGGER.error(
                        "Invalid order plan validity: %s days for PlanId: %s | ProductId: %s",
                        order_plan.validity_days,
                        order_plan.plan_id,
                        order_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=["Invalid order plan with non-positive validity."],
                    )

                if order_plan.tax_type == TaxType.EXCLUDED:
                    order_plan.sale_price += int(
                        (order_plan.sale_price * tax_percentage) // 100
                    )

                _LOGGER.debug("Order plan validated: %s", order_plan)

                gateway = await self._razorpay.get_active_gateway()
                rzp_plan_external_id = (
                    str(subscription_plan.pricing_id)
                    if subscription_plan.pricing_id
                    else str(subscription_plan.plan_id)
                )
                rzp_plan, rzp_plan_attr = next(
                    (
                        (rp, x)
                        for x in subscription_plan.attributes
                        if x.key
                        == ProductExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_PLAN
                        and x.external_id == rzp_plan_external_id
                        and (rp := RazorpayPlan(**x.key_value))
                        and gateway.id in rp.gateway_ids
                    ),
                    (None, None),
                )
                if not rzp_plan or not rzp_plan_attr:
                    _LOGGER.error(
                        "Razorpay plan not found for Subscription PlanId: %s | ProductId: %s",
                        subscription_plan.plan_id,
                        subscription_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=[
                            "Razorpay subscription plan not configured for the product."
                        ],
                    )

                billing_cycle_count = self._product_service.get_billing_cycles(
                    cycles=subscription_plan.billing_cycle_count,
                    period=subscription_plan.billing_period,
                )
                subscription = Subscription(
                    _id=UniqueId(),
                    user_id=self._user_ctx.id,
                    country_id=command.country_id,
                    product_id=subscription_plan.id,
                    product_type_id=ProductType.SUBSCRIPTION.value,
                    plan_id=subscription_plan.plan_id,
                    pricing_id=subscription_plan.pricing_id,
                    gateway_id=gateway.id,
                    billing_cycle_count=billing_cycle_count,
                    remaining_count=billing_cycle_count,
                    validity=subscription_plan.validity_days,
                    buffer_validity=subscription_plan.buffer_validity_days,
                    tax_type_id=subscription_plan.tax_type.value,
                    applied_taxes=applied_taxes,
                    created_by=self._user_ctx.id,
                )

                subscription_manage_type_attr = next(
                    (
                        x
                        for x in subscription_plan.attributes
                        if x.key
                        == ProductExtendedAttribute.Keys.SUBSCRIPTION_MANAGE_TYPE_ID
                    ),
                    None,
                )
                subscription.manage_type = parse_enum(
                    enum_cls=SubscriptionManageType,
                    val=(
                        subscription_manage_type_attr.integer
                        if subscription_manage_type_attr
                        else None
                    ),
                    fallback=SubscriptionManageType.GATEWAY,
                )
                if subscription.manage_type != SubscriptionManageType.GATEWAY:
                    _LOGGER.error(
                        "Unsupported subscription manage type: %s for PlanId: %s | ProductId: %s",
                        subscription.manage_type,
                        subscription_plan.plan_id,
                        subscription_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=["Unsupported subscription manage type."],
                    )

                expected_plan_amount = rzp_plan.amount * subscription.plan_quantity
                actual_plan_amount = (
                    subscription_plan.sale_price * subscription.plan_quantity
                )
                if expected_plan_amount != actual_plan_amount:
                    _LOGGER.error(
                        "Mismatch in plan amount: Expected %s, Actual %s for PlanId: %s | ProductId: %s",
                        expected_plan_amount,
                        actual_plan_amount,
                        subscription_plan.plan_id,
                        subscription_plan.id,
                    )
                    raise HTTPException(
                        status_code=HTTP_400_BAD_REQUEST,
                        detail=["Mismatch in subscription plan amount."],
                    )

                subscription_attributes = [
                    SubscriptionExtendedAttribute(
                        _id=UniqueId(),
                        entity_id=subscription.id,
                        type_id=ExtendedAttributeType.DOCID.value,
                        doc_id=rzp_plan_attr.id,
                        key=SubscriptionExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_PLAN_ATTRIBUTE_ID,
                    )
                ]
                rzp_subscription_option = RazorpayCreateSubscription(
                    plan_id=rzp_plan.plan_id,
                    total_count=subscription.billing_cycle_count,
                    quantity=subscription.plan_quantity,
                    notes=RazorpaySubscriptionNote(
                        gateway_id=gateway.id,
                        user_id=self._user_ctx.id,
                        subscription_id=subscription.id,
                        registered_phone_number=self._user_ctx.get_phone_number(),
                        registered_email=(
                            self._user_ctx.email_id
                            if self._user_ctx.email_id
                            else f"{self._user_ctx.get_phone_number()}@{self._app_config.email_domain}"
                        ),
                        plan_id=subscription.plan_id,
                        pricing_id=subscription.pricing_id,
                        product_id=subscription.product_id,
                        trial_plan_id=subscription.trial_plan_id,
                        trial_pricing_id=subscription.trial_pricing_id,
                    ),
                )

                if order_plan.is_trial:
                    subscription.has_trial = True
                    subscription.trial_plan_id = order_plan.plan_id
                    subscription.trial_pricing_id = order_plan.pricing_id
                    subscription.trial_validity = order_plan.validity_days
                    subscription.started_at = now + timedelta(
                        days=order_plan.validity_days
                    )

                    rzp_subscription_option.notes.trial_plan_id = order_plan.plan_id
                    rzp_subscription_option.notes.trial_pricing_id = (
                        order_plan.pricing_id
                    )

                    rzp_addon_external_id = (
                        str(order_plan.pricing_id)
                        if order_plan.pricing_id
                        else str(order_plan.plan_id)
                    )
                    rzp_addon, rzp_addon_attr = next(
                        (
                            (ra, x)
                            for x in order_plan.attributes
                            if x.key
                            == ProductExtendedAttribute.Keys.RAZORPAY_ADDON_ITEM
                            and x.external_id == rzp_addon_external_id
                            and (ra := RazorpayPlanAddonItem(**x.key_value))
                            and gateway.id in ra.gateway_ids
                        ),
                        (None, None),
                    )
                    actual_plan_amount = (
                        order_plan.sale_price * subscription.plan_quantity
                    )
                    if (
                        rzp_addon
                        and rzp_addon.amount * rzp_addon.quantity == actual_plan_amount
                    ):
                        # Trial has authentication payment when Razorpay addon matches plan amount
                        subscription.has_auth_payment = True
                        subscription_attributes.append(
                            SubscriptionExtendedAttribute(
                                _id=UniqueId(),
                                entity_id=subscription.id,
                                type_id=ExtendedAttributeType.DOCID.value,
                                doc_id=rzp_addon_attr.id,
                                key=SubscriptionExtendedAttribute.Keys.RAZORPAY_ADDON_ITEM_ATTRIBUTE_ID,
                            )
                        )
                        rzp_subscription_option.add_addon(
                            item_id=rzp_addon.item_id,
                            quantity=rzp_addon.quantity,
                        )
                    elif actual_plan_amount > 0:
                        # Trial requires payment but no pre-configured addon - no auth payment
                        subscription.has_auth_payment = False
                        rzp_subscription_option.add_addon(
                            name=order_plan.plan_title or "Trial Addon",
                            amount=actual_plan_amount,
                        )
                else:
                    # Non-trial subscriptions always require authentication payment
                    subscription.has_auth_payment = True

                rzp_subscription_option.start_at = subscription.started_at
                rzp_subscription_option.notes.has_auth_payment = (
                    subscription.has_auth_payment
                )
                _, rzp_subscription = await self._razorpay.create_subscription(
                    model=rzp_subscription_option,
                    gateway=gateway,
                )

                subscription.gateway_subscription_id = rzp_subscription.get("id")
                await self._subscription_repo.insert_async(subscription)
                await self._subscription_attr_repo.insert_bulk_async(
                    subscription_attributes
                )
                await self._subscription_event_repo.insert_async(
                    SubscriptionEvent(
                        _id=UniqueId(),
                        subscription_id=subscription.id,
                        type_id=SubscriptionEventType.SUBSCRIPTION_CREATED.value,
                        description="Subscription created successfully.",
                        visibility_id=Visibility.UNLISTED.value,
                        created_by=self._user_ctx.id,
                    )
                )

                payment_notes = RazorpaySubscriptionPaymentNote(
                    **rzp_subscription_option.notes.model_dump()
                )
                payment_notes.is_auth_payment = True

                return ValidateCartResponse(
                    gateway_id=gateway.id,
                    gateway_type=PaymentGatewayType.RAZORPAY,
                    razorpay_option=RazorpayCheckoutOption(
                        key=gateway.api_key,
                        description=subscription_plan.plan_title,
                        subscription_id=subscription.gateway_subscription_id,
                        prefill=RazorpayPrefillOption(
                            contact=self._user_ctx.get_phone_number(),
                            email=(
                                self._user_ctx.email_id
                                if self._user_ctx.email_id
                                else f"{self._user_ctx.get_phone_number()}@{self._app_config.email_domain}"
                            ),
                        ),
                        notes=payment_notes.to_rzp_notes(),
                    ),
                )

            except RazorpayError:
                raise

            except HTTPException:
                raise

            except ProductValidationError as pve:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail=["Product validation failed.", str(pve)],
                )

            except Exception as exc:
                _LOGGER.error("Error validating subscription: %s", exc)
                raise HTTPException(
                    status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=[
                        "An error occurred while validating the subscription.",
                        str(exc),
                    ],
                )

    async def handle(self, command: ValidateCartCommand) -> ValidateCartResponse:
        """Processes the ValidateCartCommand and returns a ValidateCartResponse."""

        if command.type == ValiationType.SUBSCRIPTION:
            return await self._handle_subscription(command)

        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=["Unsupported validation type."],
        )
