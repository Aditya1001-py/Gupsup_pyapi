from datetime import datetime, timedelta, timezone
from typing import List
from bson import ObjectId
from fastapi import BackgroundTasks
from ....data.repository import Repository
from ....core.logging import get_logger
from ....core.utils import parse_bool, run_catching_async
from ....core.base import BaseCommandHandler, UniqueId
from ....core.utils import Result
from ....schemas.context import UserContext, RequestContext
from ....data.models.subscription import (
    Subscription,
    SubscriptionExtendedAttribute,
    SubscriptionStatus,
    SubscriptionNote,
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
    EnrollmentNote,
    EnrollmentStatus,
)
from ....data.models.order import Order, OrderItem, OrderNote, OrderStatus, OrderItemStatus
from ....data.models.payment import (
    Payment,
    PaymentNote,
    PaymentStatus,
    PaymentCardDetail,
    PaymentUpiDetail,
    PaymentRefundStatus,
)
from ....data.models.gateway import PaymentGateway, RazorpayWebhook
from ....data.models.user import UserExtendedAttribute
from ....helpers.razorpay import IRazorpay
from ....helpers.mixpanel import IMixpanelClient, MixpanelEvents
from ....helpers.schemas.razorpay import (
    RazorpayNote,
    RazorpaySubscriptionNote,
    RazorpaySubscriptionPaymentNote,
)
from ....services.products import IProductService
from ....services.locker import ILockerService, LOCK_KEY_PREFIXES
from ....schemas.enums import ModeOfPayment, PaymentMethod, TaxType
from ....schemas.enums import Visibility
from .webhooks import (
    handle_subscription_authenticated,
    handle_subscription_activated,
    handle_subscription_charged,
    handle_subscription_paused,
    handle_subscription_resumed,
    handle_subscription_pending,
    handle_subscription_halted,
    handle_subscription_cancelled,
    handle_subscription_completed,
)
from .commands import SuccessPaymentCommand, FailedPaymentCommand, WebhookCommand

_LOGGER = get_logger(__name__)


class SuccessPaymentCommandHandler(BaseCommandHandler):

    def __init__(
        self,
        razorpay: IRazorpay,
        locker: ILockerService,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        mixpanel: IMixpanelClient,
        product_service: IProductService,
        product_repo: Repository[Product],
        product_plan_repo: Repository[ProductPlan],
        product_price_repo: Repository[ProductPrice],
        product_attr_repo: Repository[ProductExtendedAttribute],
        subscription_repo: Repository[Subscription],
        subscription_note_repo: Repository[SubscriptionNote],
        subscription_attr_repo: Repository[SubscriptionExtendedAttribute],
        enrollment_repo: Repository[Enrollment],
        enrollment_note_repo: Repository[EnrollmentNote],
        payment_repo: Repository[Payment],
        payment_note_repo: Repository[PaymentNote],
        order_repo: Repository[Order],
        order_note_repo: Repository[OrderNote],
        order_item_repo: Repository[OrderItem],
        user_attr_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._razorpay = razorpay
        self._locker = locker
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._mixpanel = mixpanel
        self._product_service = product_service
        self._product_repo = product_repo
        self._product_plan_repo = product_plan_repo
        self._product_price_repo = product_price_repo
        self._product_attr_repo = product_attr_repo
        self._subscription_repo = subscription_repo
        self._subscription_note_repo = subscription_note_repo
        self._subscription_attr_repo = subscription_attr_repo
        self._enrollment_repo = enrollment_repo
        self._enrollment_note_repo = enrollment_note_repo
        self._payment_repo = payment_repo
        self._payment_note_repo = payment_note_repo
        self._order_repo = order_repo
        self._order_note_repo = order_note_repo
        self._order_item_repo = order_item_repo
        self._user_attr_repo = user_attr_repo

    async def handle(self, command: SuccessPaymentCommand) -> Result:

        if not command.subscription_id:
            return Result.fail(
                ["Only subscription-based actions are currently supported."]
            )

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
                    return Result(succeeded=True)

                enrollment = (
                    await self._enrollment_repo.get_async_collection().find_one(
                        {
                            Enrollment.Fields.SUBSCRIPTION_ID: subscription.id,
                            Enrollment.Fields.DELETED: False,
                            Enrollment.Fields.IS_ACTIVE: True,
                        }
                    )
                )
                enrollment = self._enrollment_repo.to_entity(enrollment)
                if enrollment and enrollment.id:
                    return Result(succeeded=True)

                plan_ids = list(
                    filter(None, [subscription.plan_id, subscription.trial_plan_id])
                )
                pipeline = [
                    {
                        "$match": {
                            Product.Fields.ID: subscription.product_id,
                            Product.Fields.TYPE_ID: subscription.product_type_id,
                        }
                    },
                    {
                        "$lookup": {
                            "from": ProductPlan.__collection__,
                            "localField": Product.Fields.ID,
                            "foreignField": ProductPlan.Fields.PRODUCT_ID,
                            "pipeline": [
                                {"$match": {ProductPlan.Fields.ID: {"$in": plan_ids}}}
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
                                "localField": Product.Fields.ID,
                                "foreignField": ProductPrice.Fields.PRODUCT_ID,
                                "pipeline": [
                                    {
                                        "$match": {
                                            ProductPrice.Fields.ID: {
                                                "$in": pricing_ids
                                            },
                                            ProductPrice.Fields.PLAN_ID: {
                                                "$in": plan_ids
                                            },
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
                        _id=str(ObjectId()),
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
                        created_by=self._user_ctx.id,  # type: ignore
                    )

                    order_item = OrderItem(
                        _id=str(ObjectId()),
                        order_id=order.id,  # type: ignore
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

                    order_notes = [
                        OrderNote(
                            _id=str(ObjectId()),
                            order_id=order.id,  # type: ignore
                            order_status_id=order.status_id,
                            title="Order Initialized via Success Payment Callback",
                            visibility_id=Visibility.UNLISTED.value,
                            description=(
                                "Order record created during subscription authentication flow "
                                "initiated from the client-side success payment callback."
                            ),
                            created_by=self._user_ctx.id,  # type: ignore
                        )
                    ]

                    payment = Payment(
                        _id=str(ObjectId()),
                        order_ids=[order.id],  # type: ignore
                        gateway_id=order.gateway_id,  # type: ignore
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
                        created_by=self._user_ctx.id,  # type: ignore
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

                    payment_notes = [
                        PaymentNote(
                            _id=str(ObjectId()),
                            payment_id=payment.id,  # type: ignore
                            payment_status_id=payment.status_id,
                            title="Payment Record Added via Success Payment Callback",
                            description=(
                                "Payment record saved to the database as part of the subscription "
                                "authentication flow initiated by the client-side success payment callback."
                            ),
                            created_by=self._user_ctx.id,  # type: ignore
                            visibility_id=Visibility.UNLISTED.value,
                        )
                    ]

                    try:
                        await self._order_repo.insert_async(order)
                        await self._order_item_repo.insert_async(order_item)
                        await self._order_note_repo.insert_bulk_async(order_notes)
                        await self._payment_repo.insert_async(payment)
                        await self._payment_note_repo.insert_bulk_async(payment_notes)
                        self._mixpanel.add_transaction(
                            user_id=order.user_id,
                            amount=float(round(order.paid_amount / 100, 2)),
                            properties={
                                "order_ids": payment.order_ids,
                                "payment_id": payment.id,
                                "gateway_id": payment.gateway_id,
                                "currency": payment.currency,
                                "method": payment.method.name,
                                "external_id": payment.external_id,
                            },
                        )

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
                            self._order_note_repo.delete_by_ids_async,
                            [note.id for note in order_notes],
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
                            self._payment_note_repo.delete_by_ids_async,
                            [note.id for note in payment_notes],
                            True,
                            logger=_LOGGER,
                        )

                        raise exc

                enrollment = Enrollment(
                    _id=UniqueId(ObjectId()),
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
                    created_by=self._user_ctx.id,  # type: ignore
                )

                enrollment_notes = [
                    EnrollmentNote(
                        _id=UniqueId(ObjectId()),
                        title="Enrollment Created via Success Payment Callback",
                        description=(
                            "Enrollment record created as part of the subscription authentication flow "
                            "triggered by the client-side success payment callback."
                        ),
                        enrollment_id=enrollment.id,  # type: ignore
                        enrollment_status_id=enrollment.status_id,
                        visibility_id=Visibility.UNLISTED.value,
                        created_by=self._user_ctx.id,  # type: ignore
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
                    await self._enrollment_note_repo.insert_bulk_async(enrollment_notes)
                except Exception as exc:
                    _LOGGER.exception(
                        "An error occurred while creating enrollment (ID: %s) and related notes (Count: %d)",
                        enrollment.id,
                        len(enrollment_notes),
                    )
                    await run_catching_async(
                        self._enrollment_repo.delete_by_id_async,
                        enrollment.id,
                        True,
                        logger=_LOGGER,
                    )
                    await run_catching_async(
                        self._enrollment_note_repo.delete_by_ids_async,
                        [note.id for note in enrollment_notes],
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

                    if order_notes := locals().get("order_notes"):
                        await run_catching_async(
                            self._order_note_repo.delete_by_ids_async,
                            [note.id for note in order_notes],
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

                    if payment_notes := locals().get("payment_notes"):
                        await run_catching_async(
                            self._payment_note_repo.delete_by_ids_async,
                            [note.id for note in payment_notes],
                            True,
                            logger=_LOGGER,
                        )

                    raise exc

                enrollment_added_props = {
                    "enrollment_id": enrollment.id,
                    "enrollment_status": enrollment.status.name,
                    "enrollment_created_at": enrollment.created_at,
                    "enrollment_started_at": enrollment.started_at,
                    "enrollment_expired_at": enrollment.expired_at,
                    "enrollment_is_free": enrollment.is_free,
                    "enrollment_title": enrollment.title,
                    "enrollment_description": enrollment.description,
                    "enrollment_product_id": enrollment.product_id,
                    "subscription_id": subscription.id,
                    "subscription_status": subscription.status.name,
                }
                enrollment_added_props = {
                    k: v for k, v in enrollment_added_props.items() if v is not None
                }
                self._mixpanel.track(
                    MixpanelEvents.ENROLLMENT_ADDED, enrollment_added_props
                )

                user_attrs = await self._user_attr_repo.get_all_async(
                    func=lambda x: {
                        **x,
                        UserExtendedAttribute.Fields.ENTITY_ID: subscription.user_id,
                        UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.MIXPANEL_INITIALIZED,
                        UserExtendedAttribute.Fields.IS_ACTIVE: True,
                    },
                    include_deleted=False,
                )
                if mpattr := next(iter(user_attrs), None):
                    mpattr.boolean = False
                    await self._user_attr_repo.update_async(mpattr)

            return Result(succeeded=True)
        except Exception as exc:
            _LOGGER.exception(
                "An error occurred while processing the payment confirmation."
            )
            return Result.fail(
                [
                    "An error occurred while processing the payment confirmation. Please check your payment status.",
                    str(exc),
                ]
            )


class FailedPaymentCommandHandler(BaseCommandHandler):

    def __init__(
        self, razorpay: IRazorpay, user_ctx: UserContext, request_ctx: RequestContext
    ) -> None:
        self._razorpay = razorpay
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx

    async def handle(self, command: FailedPaymentCommand) -> Result:

        if not self._user_ctx.is_authenticated:
            return Result.fail(["Authentication required. Please log in to proceed."])
        return Result(succeeded=True)


class WebhookCommandHandler(BaseCommandHandler):
    _EVENTS = [
        "subscription.authenticated",
        "subscription.activated",
        "subscription.charged",
        "subscription.completed",
        "subscription.updated",
        "subscription.pending",
        "subscription.halted",
        "subscription.cancelled",
        "subscription.paused",
        "subscription.resumed",
        "payment.authorized",
        "payment.failed",
    ]

    def __init__(
        self,
        razorpay: IRazorpay,
        request_ctx: RequestContext,
        gateway_repo: Repository[PaymentGateway],
        razorpay_webhook_repo: Repository[RazorpayWebhook],
    ) -> None:
        self._razorpay = razorpay
        self._request_ctx = request_ctx
        self._gateway_repo = gateway_repo
        self._razorpay_webhook_repo = razorpay_webhook_repo

    async def _add_webhook(
        self,
        event_name: str,
        gateway_id: str,
        command: WebhookCommand,
        verified: bool = False,
    ) -> RazorpayWebhook:
        webhook = await self._razorpay_webhook_repo.get_async_collection().find_one(
            {RazorpayWebhook.Fields.EVENT_ID: command.event_id}
        )
        webhook = self._razorpay_webhook_repo.to_entity(webhook)
        if webhook and webhook.id:
            return webhook

        webhook = RazorpayWebhook(
            _id=UniqueId(ObjectId()),
            gateway_id=UniqueId(gateway_id),
            event_name=event_name,
            event_id=command.event_id,
            payload=command.payload,
            signature=command.signature,
            signature_verified=verified,
        )
        await self._razorpay_webhook_repo.insert_async(webhook)
        return webhook

    async def handle(self, command: WebhookCommand) -> Result:
        _event = str(command.payload_obj.get("event"))
        if _event not in self._EVENTS:
            return Result.fail(["Invalid event or not configured."])

        contains = command.payload_obj.get("contains", [])
        if not isinstance(contains, list):
            return Result.fail(["Expected 'contains' to be a list"])

        if _event.startswith("payment") and "payment" in contains:
            payment_entity = (
                command.payload_obj.get("payload", {}).get("payment", {}).get("entity")
            )
            if not payment_entity:
                return Result.fail(["Missing payment entity"])

            notes = RazorpayNote.from_rzp_notes(payment_entity.get("notes", {}))
            if not notes or not notes.gateway_id:
                return Result(succeeded=True)

            signature_verified, gateway = await self._razorpay.verify_webhook_signature(
                payload=command.payload,
                signature=command.signature,
                gateway=notes.gateway_id,
            )

            gateway_id = gateway.id if gateway else notes.gateway_id
            webhook = await self._add_webhook(
                event_name=_event,
                gateway_id=str(gateway_id),
                command=command,
                verified=signature_verified,
            )

            match (_event):
                case "payment.authorized":
                    pass
                case "payment.failed":
                    pass
                case _:
                    _LOGGER.warning(f"Unhandled Razorpay payment event: {_event}")
            return Result(succeeded=True)

        if _event.startswith("subscription") and "subscription" in contains:
            subscription_entity = (
                command.payload_obj.get("payload", {})
                .get("subscription", {})
                .get("entity")
            )
            if not subscription_entity:
                return Result.fail(["Missing subscription entity"])

            notes = RazorpayNote.from_rzp_notes(subscription_entity.get("notes", {}))
            if not notes or not notes.gateway_id:
                return Result(succeeded=True)

            signature_verified, gateway = await self._razorpay.verify_webhook_signature(
                payload=command.payload,
                signature=command.signature,
                gateway=notes.gateway_id,
            )

            gateway_id = gateway.id if gateway else notes.gateway_id
            webhook = await self._add_webhook(
                event_name=_event,
                gateway_id=str(gateway_id),
                command=command,
                verified=signature_verified,
            )

            if not webhook or not webhook.id:
                _LOGGER.warning(
                    f"Ignored Razorpay webhook: Event '{_event}' with ID '{command.event_id}' — webhook not found."
                )
                return Result(succeeded=True)

            match _event:
                case "subscription.authenticated":
                    self.tasks.add_task(handle_subscription_authenticated, webhook.id)

                case "subscription.activated":
                    self.tasks.add_task(handle_subscription_activated, webhook.id)

                case "subscription.charged":
                    self.tasks.add_task(handle_subscription_charged, webhook.id)

                case "subscription.completed":
                    self.tasks.add_task(handle_subscription_completed, webhook.id)

                case "subscription.pending":
                    self.tasks.add_task(handle_subscription_pending, webhook.id)

                case "subscription.halted":
                    self.tasks.add_task(handle_subscription_halted, webhook.id)

                case "subscription.cancelled":
                    self.tasks.add_task(handle_subscription_cancelled, webhook.id)

                case "subscription.paused":
                    self.tasks.add_task(handle_subscription_paused, webhook.id)

                case "subscription.resumed":
                    self.tasks.add_task(handle_subscription_resumed, webhook.id)

                case _:
                    _LOGGER.warning(f"Unhandled Razorpay subscription event: {_event}")
        return Result(succeeded=True)
