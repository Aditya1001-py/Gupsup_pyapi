from pydantic import Field, model_validator
from logging import getLogger
from typing import List, Optional
from fastapi import HTTPException
from starlette.status import (
    HTTP_404_NOT_FOUND,
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from datetime import datetime, timedelta, timezone
from ....core.base import UniqueId, BaseCommandHandler
from ....core.utils import parse_bool, run_catching_async
from ....data.repository import Repository
from ....schemas.context import UserContext, RequestContext
from ....schemas.responses import BaseResponse
from ....data.models.subscription import (
    Subscription,
    SubscriptionExtendedAttribute,
    SubscriptionStatus,
    SubscriptionEvent,
)
from ....data.models.product import (
    Product,
    ProductExtendedAttribute,
    ProductPlan,
    ProductPrice,
)
from ....data.models.enrollment import (
    Enrollment,
    EnrollmentMode,
    EnrollmentEvent,
    EnrollmentStatus,
)
from ....data.models.order import (
    Order,
    OrderItem,
    OrderEvent,
    OrderStatus,
    OrderItemStatus,
)
from ....data.models.payment import (
    Payment,
    PaymentEvent,
    PaymentStatus,
    PaymentCardDetail,
    PaymentUpiDetail,
    PaymentRefundStatus,
)
from ....data.models.gateway import PaymentGateway
from ....data.models.user import UserExtendedAttribute
from ....helpers.razorpay import IRazorpay
from ....helpers.models.razorpay import (
    RazorpayNote,
    RazorpaySubscriptionNote,
    RazorpaySubscriptionPaymentNote,
)
from ....services.products import IProductService
from ....services.locker import ILockerService, LOCK_KEY_PREFIXES
from ....schemas.enums import ModeOfPayment, PaymentMethod, TaxType, Visibility
from ....schemas.commands import BaseCommand

_LOGGER = getLogger(__name__)


class SuccessPaymentCommand(BaseCommand):
    gateway_id: UniqueId = Field(..., description="Identifier for the payment gateway.")
    signature: str = Field(
        ...,
        description="Signature for the successful transaction to verify its authenticity.",
    )
    payment_id: str = Field(
        ..., description="Identifier for the payment associated with the transaction."
    )
    order_id: Optional[str] = Field(
        default=None, description="Optional identifier for the order, if applicable."
    )
    subscription_id: Optional[str] = Field(
        default=None,
        description="Optional identifier for the subscription, if applicable.",
    )


class SuccessPaymentResponse(BaseResponse):

    message: Optional[str] = Field(
        default=None, description="Optional message providing additional information."
    )


class SuccessPaymentCommandHandler(BaseCommandHandler):

    def __init__(
        self,
        razorpay: IRazorpay,
        locker: ILockerService,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        product_service: IProductService,
        product_repo: Repository[Product],
        product_plan_repo: Repository[ProductPlan],
        product_price_repo: Repository[ProductPrice],
        product_attr_repo: Repository[ProductExtendedAttribute],
        subscription_repo: Repository[Subscription],
        subscription_event_repo: Repository[SubscriptionEvent],
        subscription_attr_repo: Repository[SubscriptionExtendedAttribute],
        enrollment_repo: Repository[Enrollment],
        enrollment_event_repo: Repository[EnrollmentEvent],
        payment_repo: Repository[Payment],
        payment_event_repo: Repository[PaymentEvent],
        order_repo: Repository[Order],
        order_event_repo: Repository[OrderEvent],
        order_item_repo: Repository[OrderItem],
        user_attr_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._razorpay = razorpay
        self._locker = locker
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._product_service = product_service
        self._product_repo = product_repo
        self._product_plan_repo = product_plan_repo
        self._product_price_repo = product_price_repo
        self._product_attr_repo = product_attr_repo
        self._subscription_repo = subscription_repo
        self._subscription_event_repo = subscription_event_repo
        self._subscription_attr_repo = subscription_attr_repo
        self._enrollment_repo = enrollment_repo
        self._enrollment_event_repo = enrollment_event_repo
        self._payment_repo = payment_repo
        self._payment_event_repo = payment_event_repo
        self._order_repo = order_repo
        self._order_event_repo = order_event_repo
        self._order_item_repo = order_item_repo
        self._user_attr_repo = user_attr_repo

    async def _handle_subscription_payment(
        self, command: SuccessPaymentCommand
    ) -> SuccessPaymentResponse:

        try:
            verified, gateway = await self._razorpay.verify_subscription_signature(
                subscription_id=command.subscription_id,
                payment_id=command.payment_id,
                signature=command.signature,
                gateway=command.gateway_id,
            )
            if not verified:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Signature verification failed for the subscription payment.",
                )

            rzp_client, _ = await self._razorpay.get_client(
                scan_parent_gateways=False,
                include_inactive_gateways=False,
                gateway=gateway,
            )

            rzp_subscription = rzp_client.subscription.fetch(command.subscription_id)
            rzp_subscription_note = RazorpaySubscriptionNote.from_rzp_notes(
                rzp_subscription.get("notes", {})
            )
            if not rzp_subscription_note:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Missing or invalid notes in Razorpay subscription response.",
                )

            rzp_payment = rzp_client.payment.fetch(command.payment_id)
            rzp_payment_note = RazorpaySubscriptionPaymentNote.from_rzp_notes(
                rzp_payment.get("notes", {})
            )
            if not rzp_payment_note:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Missing or invalid subscription payment notes in Razorpay payment response.",
                )

            if (
                rzp_payment_note.subscription_id
                != rzp_subscription_note.subscription_id
            ):
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="The payment does not belong to the specified subscription.",
                )

            lock_key = f"{Subscription.__name__.lower()}:byid:{rzp_subscription_note.subscription_id}:proccess"
            async with await self._locker.acquire(lock_key, 120):
                subscription = await self._subscription_repo.get_by_id_async(
                    id=rzp_subscription_note.subscription_id, include_deleted=False
                )

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception(
                "An error occurred while handling subscription success payment command."
            )
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail=[
                    "An error occurred while verifying the subscription payment.",
                    str(exc),
                ],
            )

    async def handle(self, command: SuccessPaymentCommand) -> SuccessPaymentResponse:

        try:
            verified, gateway = await self._razorpay.verify_subscription_signature(
                subscription_id=command.subscription_id,
                payment_id=command.payment_id,
                signature=command.signature,
                gateway=command.gateway_id,
            )
            if not verified:
                raise RuntimeError("Signature verification failed.")

            rzp_client, _ = await self._razorpay.get_client(
                scan_parent_gateways=False,
                include_inactive_gateways=False,
                gateway=gateway,
            )

            rzp_subscription = rzp_client.subscription.fetch(command.subscription_id)  # type: ignore
            rzp_subscription_note = RazorpaySubscriptionNote.from_rzp_notes(
                rzp_subscription.get("notes", {})
            )
            if not rzp_subscription_note:
                raise ValueError(
                    "Missing or invalid notes in Razorpay subscription response."
                )

            rzp_payment = rzp_client.payment.fetch(command.payment_id)  # type: ignore
            rzp_payment_note = RazorpaySubscriptionPaymentNote.from_rzp_notes(
                rzp_payment.get("notes", {})
            )
            if not rzp_payment_note:
                raise ValueError(
                    "Missing or invalid subscription payment notes in Razorpay payment response."
                )

            # Validate linkage between subscription and payment
            if (
                rzp_payment_note.subscription_id
                != rzp_subscription_note.subscription_id
            ):
                raise ValueError(
                    "The payment does not belong to the specified subscription."
                )

            lock_key = LOCK_KEY_PREFIXES.get(
                Subscription.__name__.lower(), f"{Subscription.__name__.lower()}:{{}}"
            ).format(f"byid:{rzp_subscription_note.subscription_id}:proccess")

            async with await self._locker.acquire(lock_key, 120):
                subscription = await self._subscription_repo.get_by_id_async(
                    id=rzp_subscription_note.subscription_id, include_deleted=False
                )
                if not subscription:
                    raise ValueError(
                        f"Subscription not found for ID: {rzp_subscription_note.subscription_id}."
                    )

                if subscription.status == SubscriptionStatus.AUTHENTICATED:
                    return SuccessPaymentResponse(succeeded=True)

                enrollment = (
                    await self._enrollment_repo.get_async_collection().find_one(
                        {
                            Enrollment.F.SUBSCRIPTION_ID: subscription.id,
                            Enrollment.F.DELETED: False,
                            Enrollment.F.IS_ACTIVE: True,
                        }
                    )
                )
                enrollment = self._enrollment_repo.to_entity(enrollment)
                if enrollment and enrollment.id:
                    return SuccessPaymentResponse(succeeded=True)

                plan_ids = list(
                    filter(None, [subscription.plan_id, subscription.trial_plan_id])
                )
                pipeline = [
                    {
                        "$match": {
                            Product.F.ID: subscription.product_id,
                            Product.F.TYPE_ID: subscription.product_type_id,
                        }
                    },
                    {
                        "$lookup": {
                            "from": ProductPlan.__collection__,
                            "localField": Product.F.ID,
                            "foreignField": ProductPlan.F.PRODUCT_ID,
                            "pipeline": [
                                {"$match": {ProductPlan.F.ID: {"$in": plan_ids}}}
                            ],
                            "as": "plans",
                        }
                    },
                ]

                if subscription.pricing_id or subscription.trial_pricing_id:
                    pricing_ids = list(
                        filter(
                            None,
                            [subscription.pricing_id, subscription.trial_pricing_id],
                        )
                    )
                    pipeline.append(
                        {
                            "$lookup": {
                                "from": ProductPrice.__collection__,
                                "localField": Product.F.ID,
                                "foreignField": ProductPrice.F.PRODUCT_ID,
                                "pipeline": [
                                    {
                                        "$match": {
                                            ProductPrice.F.ID: {"$in": pricing_ids},
                                            ProductPrice.F.PLAN_ID: {"$in": plan_ids},
                                        }
                                    }
                                ],
                                "as": "prices",
                            }
                        }
                    )

                cursor = self._product_repo.get_async_collection().aggregate(pipeline)
                entity = next(iter(await cursor.to_list(None)), None)
                if not (product_entity := self._product_repo.to_entity(entity)):
                    raise ValueError(
                        f"Product not found for ID: {subscription.product_id}."
                    )

                plan_entities = (
                    [
                        _it
                        for x in entity.get("plans", [])
                        if x and (_it := self._product_plan_repo.to_entity(x))
                    ]
                    if entity
                    else []
                )
                if not (
                    plan_entity := next(
                        (x for x in plan_entities if x.id == subscription.plan_id), None
                    )
                ):
                    raise ValueError(
                        f"Plan with ID '{subscription.plan_id}' not found or is invalid."
                    )

                price_entities: List[ProductPrice] = []
                if entity and (entities := entity.get("prices", [])):
                    price_entities = [
                        _it
                        for x in entities
                        if x and (_it := self._product_price_repo.to_entity(x))
                    ]

                price_entity = next(
                    (x for x in price_entities if x.id == subscription.pricing_id), None
                )

                if subscription.has_auth_payment:
                    validation_plan = plan_entity.model_copy(deep=True)
                    validation_price = (
                        price_entity.model_copy(deep=True) if price_entity else None
                    )
                    if subscription.has_trial:
                        if not (
                            validation_plan := next(
                                (
                                    x
                                    for x in plan_entities
                                    if x.id == subscription.trial_plan_id
                                ),
                                None,
                            )
                        ):
                            raise ValueError(
                                f"Plan with ID '{subscription.plan_id}' not found or is invalid."
                            )
                        validation_price = next(
                            (
                                x
                                for x in price_entities
                                if x.id == subscription.trial_pricing_id
                            ),
                            None,
                        )

                    order = Order(
                        _id=self._request_ctx.unique_id(),
                        user_id=subscription.user_id,
                        country_id=subscription.country_id,
                        subscription_id=subscription.id,
                        applied_taxes=subscription.applied_taxes,
                        mode_of_payment_id=ModeOfPayment.PAYMENT_GATEWAY.value,
                        status_id=OrderStatus.SUCCESS.value,
                        gateway_id=subscription.gateway_id,
                        gateway_order_id=rzp_payment.get("order_id"),
                        gateway_fee_amount=int(rzp_payment.get("fee") or 0) or None,
                        gateway_tax_amount=int(rzp_payment.get("tax") or 0) or None,
                        is_paid=True,
                        closed_at=datetime.now(timezone.utc),
                        created_by=self._user_ctx.id,
                    )

                    order_item = OrderItem(
                        _id=self._request_ctx.unique_id(),
                        order_id=order.id,
                        product_type_id=subscription.product_type_id,
                        product_id=subscription.product_id,
                        plan_id=validation_plan.id,
                        sku=product_entity.sku,
                        title=validation_plan.title,
                        description=validation_plan.description,
                        actual_amount=(
                            validation_plan.marked_price * subscription.plan_quantity
                        ),
                        tax_type_id=subscription.tax_type_id,
                        applied_tax_ids=[x.id for x in subscription.applied_taxes],
                        fee_type_id=subscription.fee_type_id,
                        fee_applied_type_id=subscription.fee_applied_type_id,
                        fee_percentage=subscription.fee_percentage,
                        status_id=OrderItemStatus.SUCCESS.value,
                    )

                    sale_price = (
                        validation_plan.sale_price or validation_plan.marked_price
                    )
                    if validation_price:
                        order_item.pricing_id = validation_price.id
                        sale_price = validation_price.sale_price

                    sale_price = subscription.plan_quantity * sale_price
                    order_item.discount_amount = order_item.actual_amount - sale_price

                    tax_percentage = sum(
                        x.percentage for x in subscription.applied_taxes
                    )
                    if subscription.tax_type == TaxType.INCLUDED:
                        cost_price = (sale_price * 100) // (100 + tax_percentage)
                        order_item.tax_amount = int(sale_price - cost_price)
                    elif subscription.tax_type == TaxType.EXCLUDED:
                        order_item.tax_amount = int(
                            (sale_price * tax_percentage) // 100
                        )
                        sale_price += order_item.tax_amount

                    if sale_price != int(rzp_payment.get("amount", 0)):
                        raise ValueError(
                            f"Mismatch in sale price: expected {sale_price}, but "
                            f"got {rzp_payment.get('amount', 0)} from authorized payment."
                        )

                    order_item.paid_amount = sale_price
                    order.actual_amount = order_item.actual_amount
                    order.discount_amount = order_item.discount_amount
                    order.paid_amount = order_item.paid_amount
                    order.tax_amount = order_item.tax_amount
                    order.fee_amount = order_item.fee_amount
                    order.promo_discount_amount = order_item.promo_discount_amount

                    order_events = [
                        OrderEvent(
                            _id=self._request_ctx.unique_id(),
                            order_id=order.id,
                            order_status_id=order.status_id,
                            title="Order Initialized via Success Payment Callback",
                            visibility_id=Visibility.UNLISTED.value,
                            description=(
                                "Order record created during subscription authentication flow "
                                "initiated from the client-side success payment callback."
                            ),
                            created_by=self._user_ctx.id,
                        )
                    ]

                    payment = Payment(
                        _id=self._request_ctx.unique_id(),
                        order_ids=[order.id],
                        gateway_id=order.gateway_id,
                        country_id=order.country_id,
                        user_id=order.user_id,
                        currency=rzp_payment.get("currency", "INR"),
                        amount=int(rzp_payment.get("amount", 0)),
                        refund_amount=int(rzp_payment.get("amount_refunded", 0)),
                        status_id=PaymentStatus.from_rzp(
                            rzp_payment.get("status")
                        ).value,
                        refund_status_id=PaymentRefundStatus.from_rzp(
                            rzp_payment.get("refund_status")
                        ).value,
                        external_id=rzp_payment.get("id"),
                        method_id=PaymentMethod.from_rzp(
                            rzp_payment.get("method")
                        ).value,
                        vpa=rzp_payment.get("vpa"),
                        card_id=rzp_payment.get("card_id"),
                        wallet=rzp_payment.get("wallet"),
                        created_by=self._user_ctx.id,
                    )

                    if payment.method == PaymentMethod.CARD:
                        if pcard := rzp_payment.get("card"):
                            payment.card_detail = PaymentCardDetail(
                                id=pcard.get("id"),
                                name=pcard.get("name"),
                                last4=int(pcard.get("last4") or 0),
                                network=pcard.get("network"),
                                issuer=pcard.get("issuer"),
                                emi=parse_bool(pcard.get("emi")),
                                sub_type=pcard.get("sub_type"),
                            )

                    elif payment.method == PaymentMethod.UPI:
                        if pupi := rzp_payment.get("upi"):
                            payment.upi_detail = PaymentUpiDetail(
                                vpa=pupi.get("vpa"),
                                payer_account_type=pupi.get("payer_account_type"),
                                flow=pupi.get("flow"),
                            )

                    payment_events = [
                        PaymentEvent(
                            _id=self._request_ctx.unique_id(),
                            payment_id=payment.id,
                            payment_status_id=payment.status_id,
                            title="Payment Record Added via Success Payment Callback",
                            description=(
                                "Payment record saved to the database as part of the subscription "
                                "authentication flow initiated by the client-side success payment callback."
                            ),
                            created_by=self._user_ctx.id,
                            visibility_id=Visibility.UNLISTED.value,
                        )
                    ]

                    try:
                        await self._order_repo.insert_async(order)
                        await self._order_item_repo.insert_async(order_item)
                        await self._order_event_repo.insert_bulk_async(order_events)
                        await self._payment_repo.insert_async(payment)
                        await self._payment_event_repo.insert_bulk_async(payment_events)

                    except Exception as exc:
                        _LOGGER.exception(
                            "Exception occurred during payment/order insert operations"
                        )
                        await run_catching_async(
                            self._order_repo.delete_by_id_async,
                            order.id,
                            True,
                            logger=_LOGGER,
                        )
                        await run_catching_async(
                            self._order_item_repo.delete_by_id_async,
                            order_item.id,
                            True,
                            logger=_LOGGER,
                        )
                        await run_catching_async(
                            self._order_event_repo.delete_by_ids_async,
                            [event.id for event in order_events],
                            True,
                            logger=_LOGGER,
                        )
                        await run_catching_async(
                            self._payment_repo.delete_by_id_async,
                            payment.id,
                            True,
                            logger=_LOGGER,
                        )
                        await run_catching_async(
                            self._payment_event_repo.delete_by_ids_async,
                            [event.id for event in payment_events],
                            True,
                            logger=_LOGGER,
                        )

                        raise exc

                enrollment = Enrollment(
                    _id=self._request_ctx.unique_id(),
                    user_id=subscription.user_id,
                    subscription_id=subscription.id,
                    country_id=subscription.country_id,
                    product_type_id=subscription.product_type_id,
                    product_id=subscription.product_id,
                    title=plan_entity.title,
                    description=plan_entity.description,
                    started_at=(subscription.started_at or datetime.now(timezone.utc)),
                    mode_id=EnrollmentMode.GATEWAY.value,
                    status_id=EnrollmentStatus.UNDER_REVIEW.value,
                    created_by=self._user_ctx.id,
                )

                enrollment_events = [
                    EnrollmentEvent(
                        _id=self._request_ctx.unique_id(),
                        title="Enrollment Created via Success Payment Callback",
                        description=(
                            "Enrollment record created as part of the subscription authentication flow "
                            "triggered by the client-side success payment callback."
                        ),
                        enrollment_id=enrollment.id,
                        enrollment_status_id=enrollment.status_id,
                        visibility_id=Visibility.UNLISTED.value,
                        created_by=self._user_ctx.id,
                        extras={"InitialStatus": enrollment.status.name},
                    )
                ]

                if subscription.has_trial:
                    enrollment.status = EnrollmentStatus.TRIAL
                    enrollment.started_at = datetime.now(timezone.utc)
                    enrollment.expired_at = datetime.now(timezone.utc) + timedelta(
                        days=subscription.trial_validity or 1
                    )
                else:
                    enrollment_status = EnrollmentStatus.PENDING_PAYMENT
                    if subscription.status == SubscriptionStatus.ACTIVE:
                        enrollment_status = EnrollmentStatus.ACTIVE

                    enrollment.status = enrollment_status
                    started_at = subscription.started_at or datetime.now(timezone.utc)
                    enrollment.expired_at = started_at + timedelta(
                        days=subscription.validity
                    )
                    if subscription.buffer_validity:
                        enrollment.buffer_expired_at = (
                            enrollment.expired_at
                            + timedelta(days=subscription.buffer_validity)
                        )

                try:
                    await self._enrollment_repo.insert_async(enrollment)
                    await self._enrollment_event_repo.insert_bulk_async(
                        enrollment_events
                    )
                except Exception as exc:
                    _LOGGER.exception(
                        "An error occurred while creating enrollment (ID: %s) and related events (Count: %d)",
                        enrollment.id,
                        len(enrollment_events),
                    )
                    await run_catching_async(
                        self._enrollment_repo.delete_by_id_async,
                        enrollment.id,
                        True,
                        logger=_LOGGER,
                    )
                    await run_catching_async(
                        self._enrollment_event_repo.delete_by_ids_async,
                        [event.id for event in enrollment_events],
                        True,
                        logger=_LOGGER,
                    )

                    if order := locals().get("order"):
                        await run_catching_async(
                            self._order_repo.delete_by_id_async,
                            order.id,
                            True,
                            logger=_LOGGER,
                        )

                    if order_item := locals().get("order_item"):
                        await run_catching_async(
                            self._order_item_repo.delete_by_id_async,
                            order_item.id,
                            True,
                            logger=_LOGGER,
                        )

                    if order_events := locals().get("order_events"):
                        await run_catching_async(
                            self._order_event_repo.delete_by_ids_async,
                            [event.id for event in order_events],
                            True,
                            logger=_LOGGER,
                        )

                    if payment := locals().get("payment"):
                        await run_catching_async(
                            self._payment_repo.delete_by_id_async,
                            payment.id,
                            True,
                            logger=_LOGGER,
                        )

                    if payment_events := locals().get("payment_events"):
                        await run_catching_async(
                            self._payment_event_repo.delete_by_ids_async,
                            [event.id for event in payment_events],
                            True,
                            logger=_LOGGER,
                        )

                    raise exc

            return SuccessPaymentResponse(succeeded=True)
        except Exception as exc:
            _LOGGER.exception(
                "An error occurred while processing the payment confirmation."
            )
            return SuccessPaymentResponse(
                succeeded=False,
                messages=[
                    "An error occurred while processing the payment confirmation. Please check your payment status.",
                    str(exc),
                ],
            )
