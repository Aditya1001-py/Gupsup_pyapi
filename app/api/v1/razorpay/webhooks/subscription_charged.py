from bson import ObjectId
from pprint import pformat
from json import loads as json_loads
from datetime import datetime, timedelta, timezone
from asyncio import sleep as await_sleep

from .....data.repository import Repository
from .....data.models.product import Product, ProductPlan, ProductPrice
from .....data.models.gateway import RazorpayWebhook
from .....data.models.enrollment import Enrollment, EnrollmentStatus, EnrollmentNote
from .....data.models.subscription import Subscription, SubscriptionNote
from .....data.models.order import Order, OrderItem, OrderNote, OrderStatus, OrderItemStatus
from .....data.models.payment import (
    Payment,
    PaymentMethod,
    PaymentNote,
    PaymentStatus,
    PaymentRefundStatus,
    PaymentCardDetail,
    PaymentUpiDetail,
)
from .....data.models.user import UserExtendedAttribute
from .....helpers.razorpay import IRazorpay
from .....helpers.mixpanel import IMixpanelClient, MixpanelEvents
from .....helpers.schemas.razorpay import RazorpaySubscriptionNote
from .....core.logging import get_logger
from .....core.utils import parse_bool, datetime_now, run_catching_async, to_utc
from .....services.locker import ILockerService, LOCK_KEY_PREFIXES
from .....schemas.enums import Visibility
from .....schemas.enums import ModeOfPayment, TaxType
from .....schemas.context import UserContext
from .....container import initialize_container, resolve

_LOGGER = get_logger(__name__)


async def handle_subscription_charged(webhook_id: str):
    await await_sleep(10)

    container = initialize_container(is_tasks=True)
    try:
        webhook_repo = resolve(Repository[RazorpayWebhook], container)
        webhook = await webhook_repo.get_by_id_async(webhook_id)
        if not webhook or webhook.is_processed:
            return

        razorpay = resolve(IRazorpay, container)
        if not webhook.signature_verified:
            verified, payment_gateway = await razorpay.verify_webhook_signature(
                payload=webhook.payload,
                signature=webhook.signature,
                gateway=webhook.gateway_id,
            )
            if not verified or not payment_gateway:
                raise RuntimeError("Webhook signature verification failed.")
            webhook.gateway_id = str(payment_gateway.id)

        webhook_payload = json_loads(webhook.payload)
        if not (
            rzp_subscription_id := (
                webhook_payload.get("payload", {})
                .get("subscription", {})
                .get("entity", {})
                .get("id")
            )
        ):
            raise ValueError(
                "Razorpay subscription ID is missing in the webhook payload."
            )

        if not (
            rzp_payment_id := (
                webhook_payload.get("payload", {})
                .get("payment", {})
                .get("entity", {})
                .get("id")
            )
        ):
            raise ValueError("Razorpay payment ID is missing in the webhook payload.")

        # Use existing client if available, otherwise resolve from webhook
        rzp_client, payment_gateway = await razorpay.get_client(
            scan_parent_gateways=False,
            include_inactive_gateways=False,
            gateway=locals().get("payment_gateway", webhook.gateway_id),
        )

        rzp_subscription = rzp_client.subscription.fetch(rzp_subscription_id)  # type: ignore
        if not (
            rzp_subscription_note := RazorpaySubscriptionNote.from_rzp_notes(
                rzp_subscription.get("notes", {})
            )
        ):
            raise ValueError("Failed to parse Razorpay subscription notes.")

        if not (rzp_payment := rzp_client.payment.fetch(rzp_payment_id)):  # type: ignore
            raise ValueError(
                f"Payment not found for Razorpay Payment ID: {rzp_payment_id}."
            )

        if not (rzp_order_id := rzp_payment.get("order_id")):
            raise ValueError(
                f"Order ID is missing in the Razorpay payment (Payment ID: {rzp_payment_id})."
            )

        mixpanel = resolve(IMixpanelClient, container)
        mixpanel.identify(str(rzp_subscription_note.user_id))

        lock_service = resolve(ILockerService, container)
        lock_key = LOCK_KEY_PREFIXES.get(
            Subscription.__name__.lower(), f"{Subscription.__name__.lower()}:{{}}"
        ).format(f"byid:{rzp_subscription_note.subscription_id}:proccess")

        async with await lock_service.acquire(lock_key, 120):
            subscription_repo = resolve(Repository[Subscription], container)
            if not (
                subscription := await subscription_repo.get_by_id_async(
                    rzp_subscription_note.subscription_id, False
                )
            ):
                raise ValueError(
                    f"Subscription not found for ID: {rzp_subscription_note.subscription_id}."
                )

            enrollment_repo = resolve(Repository[Enrollment], container)
            enrollment_note_repo = resolve(Repository[EnrollmentNote], container)
            enrollment = await enrollment_repo.get_async_collection().find_one(
                {
                    Enrollment.Fields.SUBSCRIPTION_ID: subscription.id,
                    Enrollment.Fields.DELETED: False,
                    Enrollment.Fields.IS_ACTIVE: True,
                }
            )
            if not (enrollment := enrollment_repo.to_entity(enrollment)):
                raise ValueError(
                    f"No active enrollment found for subscription ID: {subscription.id}. "
                    f"This may be due to delayed consistency. Webhook handling failed."
                )

            order_repo = resolve(Repository[Order], container)
            order = await order_repo.get_async_collection().find_one(
                {
                    Order.Fields.GATEWAY_ORDER_ID: rzp_order_id,
                    Order.Fields.SUBSCRIPTION_ID: enrollment.subscription_id,
                    Order.Fields.USER_ID: enrollment.user_id,
                    Order.Fields.DELETED: False,
                }
            )
            if (order := order_repo.to_entity(order)) and order.id:
                raise RuntimeError(
                    "Order has already been processed. Duplicate handling is not allowed."
                )

            user_ctx = resolve(UserContext, container)
            subscription.update_with_rzp(rzp_subscription)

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
                            {"$match": {ProductPlan.Fields.ID: subscription.plan_id}}
                        ],
                        "as": "plans",
                    }
                },
            ]

            if subscription.pricing_id:
                pipeline.append(
                    {
                        "$lookup": {
                            "from": ProductPrice.__collection__,
                            "localField": Product.Fields.ID,
                            "foreignField": ProductPrice.Fields.PRODUCT_ID,
                            "pipeline": [
                                {
                                    "$match": {
                                        ProductPrice.Fields.ID: subscription.pricing_id,
                                        ProductPrice.Fields.PLAN_ID: subscription.plan_id,
                                    }
                                }
                            ],
                            "as": "prices",
                        }
                    }
                )

            _LOGGER.debug("Product Pipeline: %s", pformat(pipeline))
            product_repo = resolve(Repository[Product], container)
            cursor = product_repo.get_async_collection().aggregate(pipeline)
            entity = next(iter(await cursor.to_list(None)), None)
            if not entity or not (product_entity := product_repo.to_entity(entity)):
                raise ValueError(
                    f"Product not found for ID: {subscription.product_id}."
                )

            plan_repo = resolve(Repository[ProductPlan], container)
            if not (
                plan_entity := next(
                    (
                        _it
                        for data in entity.get("plans", [])
                        if (_it := plan_repo.to_entity(data)) is not None
                        and _it.id == subscription.plan_id
                    ),
                    None,
                )
            ):
                raise ValueError(
                    f"Plan with ID '{subscription.plan_id}' not found or is invalid."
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
                gateway_order_id=rzp_order_id,
                gateway_fee_amount=int(rzp_payment.get("fee") or 0) or None,
                gateway_tax_amount=int(rzp_payment.get("tax") or 0) or None,
                is_paid=True,
                paid_at=datetime.fromtimestamp(int(rzp_payment.get("created_at")), tz=timezone.utc),
                is_recurring=True,
                closed_at=datetime.now(timezone.utc),
                created_by=user_ctx.id,  # type: ignore
            )

            order_item = OrderItem(
                _id=str(ObjectId()),
                order_id=order.id,  # type: ignore
                product_type_id=subscription.product_type_id,
                product_id=subscription.product_id,
                plan_id=plan_entity.id,
                sku=product_entity.sku,
                title=plan_entity.title,
                description=plan_entity.description,
                actual_amount=(plan_entity.marked_price * subscription.plan_quantity),
                tax_type_id=subscription.tax_type_id,
                applied_tax_ids=[x.id for x in subscription.applied_taxes],
                fee_type_id=subscription.fee_type_id,
                fee_applied_type_id=subscription.fee_applied_type_id,
                fee_percentage=subscription.fee_percentage,
                status_id=OrderItemStatus.SUCCESS.value,
            )

            sale_price = plan_entity.sale_price or plan_entity.marked_price

            price_repo = resolve(Repository[ProductPrice], container)
            if subscription.pricing_id:
                if not (
                    price_entity := next(
                        (
                            _it
                            for x in entity.get("prices", [])
                            if (_it := price_repo.to_entity(x)) is not None
                        ),
                        None,
                    )
                ):
                    raise ValueError(
                        f"Pricing entity with ID '{subscription.pricing_id}' not found or is invalid."
                    )

                order_item.pricing_id = price_entity.id
                sale_price = price_entity.sale_price

            sale_price = subscription.plan_quantity * sale_price
            order_item.discount_amount = order_item.actual_amount - sale_price

            tax_percentage = sum(x.percentage for x in subscription.applied_taxes)
            if subscription.tax_type == TaxType.INCLUDED:
                cost_price = (sale_price * 100) // (100 + tax_percentage)
                order_item.tax_amount = int(sale_price - cost_price)
            elif subscription.tax_type == TaxType.EXCLUDED:
                order_item.tax_amount = int((sale_price * tax_percentage) // 100)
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
                    title="Order Initialized via Webhook",
                    visibility_id=Visibility.UNLISTED.value,
                    description=(
                        f"Order record created as part of subscription charged flow "
                        f"triggered by webhook event (Webhook ID: {webhook_id})."
                    ),
                    created_by=user_ctx.id,  # type: ignore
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
                status_id=PaymentStatus.from_rzp(rzp_payment.get("status")).value,
                refund_status_id=PaymentRefundStatus.from_rzp(
                    rzp_payment.get("refund_status")
                ).value,
                external_id=rzp_payment.get("id"),
                method_id=PaymentMethod.from_rzp(rzp_payment.get("method")).value,
                vpa=rzp_payment.get("vpa"),
                card_id=rzp_payment.get("card_id"),
                wallet=rzp_payment.get("wallet"),
                created_by=user_ctx.id,  # type: ignore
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
                    title="Payment Record Added via Webhook",
                    description=(
                        f"Payment record saved to the database automatically upon receiving "
                        f"webhook event (Webhook ID: {webhook_id}) from the payment gateway."
                    ),
                    created_by=user_ctx.id,  # type: ignore
                    visibility_id=Visibility.UNLISTED.value,
                )
            ]

            order_item_repo = resolve(Repository[OrderItem], container)
            order_note_repo = resolve(Repository[OrderNote], container)
            payment_repo = resolve(Repository[Payment], container)
            payment_note_repo = resolve(Repository[PaymentNote], container)
            subscription_note_repo = resolve(Repository[SubscriptionNote], container)

            enrollment.status = EnrollmentStatus.ACTIVE
            enrollment.expired_at = (
                enrollment.expired_at or subscription.started_at or datetime_now()
            ) + timedelta(days=subscription.validity)
            enrollment.buffer_expired_at = (
                enrollment.expired_at + timedelta(days=subscription.buffer_validity)
                if subscription.buffer_validity
                else None
            )
            enrollment.modified_at = datetime_now()
            enrollment.modified_by = user_ctx.id

            enrollment_notes = [
                EnrollmentNote(
                    _id=str(ObjectId()),
                    title="Recurring Subscription Payment Received",
                    description=(
                        f"Enrollment status retained as **{enrollment.status.name}** after receiving recurring payment via "
                        f"Razorpay webhook (Webhook ID: {webhook.id}). "
                        f"Enrollment validity updated as per subscription terms."
                    ),
                    enrollment_id=enrollment.id,  # type: ignore
                    enrollment_status_id=enrollment.status_id,
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=user_ctx.id,  # type: ignore
                )
            ]

            subscription.modified_at = datetime_now()
            subscription.modified_by = user_ctx.id

            subscription_notes = [
                SubscriptionNote(
                    _id=str(ObjectId()),
                    subscription_id=subscription.id,  # type: ignore
                    subscription_status_id=subscription.status_id,
                    title="Recurring Payment Processed",
                    description=(
                        f"A recurring payment was successfully processed for the subscription "
                        f"(Razorpay Payment ID: {rzp_payment_id}). "
                        f"Triggered via webhook event (ID: {webhook.id})."
                    ),
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=user_ctx.id,  # type: ignore
                )
            ]

            order_amount = float(round(order.paid_amount / 100, 2))
            try:
                await order_repo.insert_async(order)
                await order_item_repo.insert_async(order_item)
                await order_note_repo.insert_bulk_async(order_notes)

                await payment_repo.insert_async(payment)
                await payment_note_repo.insert_bulk_async(payment_notes)

                await enrollment_repo.update_async(enrollment)
                await enrollment_note_repo.insert_bulk_async(enrollment_notes)

                await subscription_repo.update_async(subscription)
                await subscription_note_repo.insert_bulk_async(subscription_notes)

                mixpanel.add_transaction(
                    user_id=order.user_id,
                    amount=order_amount,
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
                    "An error occurred while creating/updating enrollment (ID: %s) and related notes (Count: %d)",
                    enrollment.id,
                    len(enrollment_notes),
                )

                items = [
                    (
                        enrollment_note_repo.delete_by_ids_async,
                        [note.id for note in enrollment_notes],
                    ),
                    (order_repo.delete_by_id_async, order.id),
                    (order_item_repo.delete_by_id_async, order_item.id),
                    (
                        order_note_repo.delete_by_ids_async,
                        [note.id for note in order_notes],
                    ),
                    (payment_repo.delete_by_id_async, payment.id),
                    (
                        payment_note_repo.delete_by_ids_async,
                        [note.id for note in payment_notes],
                    ),
                    (
                        subscription_note_repo.delete_by_ids_async,
                        [note.id for note in subscription_notes],
                    ),
                ]

                for delete_fn, arg in items:
                    await run_catching_async(delete_fn, arg, True, logger=_LOGGER)

                raise exc

        try:

            charged_props = {
                "subscription_id": subscription.id,
                "subscription_status": subscription.status.name,
                "product_id": subscription.product_id,
                "product_title": product_entity.title,
                "plan_id": subscription.plan_id,
                "plan_title": plan_entity.title,
                "pricing_id": subscription.pricing_id,
                "charged_amount": order_amount,
                "razorpay_subcription_id": rzp_subscription_id,
                "razorpay_payment_id": rzp_payment_id,
            }
            charged_props = {k: v for k, v in charged_props.items() if v is not None}
            mixpanel.track(MixpanelEvents.SUBSCRIPTION_CHARGED, charged_props)

            modified_props = {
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
            modified_props = {k: v for k, v in modified_props.items() if v is not None}
            mixpanel.track(MixpanelEvents.ENROLLMENT_MODIFIED, modified_props)

            user_attr_repo = resolve(Repository[UserExtendedAttribute], container)
            user_attrs = await user_attr_repo.get_all_async(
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
                await user_attr_repo.update_async(mpattr)

        except Exception as exc:
            _LOGGER.exception(f"Error while register mixpanel event: {webhook_id}")

        webhook.is_processed = True
        webhook.processed_at = datetime_now()
        await webhook_repo.update_async(webhook)

    except Exception as exc:
        _LOGGER.exception(f"Error while processing Razorpay webhook ID: {webhook_id}")

        try:
            webhook_repo = resolve(Repository[RazorpayWebhook], container)
            if not (webhook := locals().get("webhook")):
                webhook = await webhook_repo.get_by_id_async(webhook_id, False)
                if not webhook:
                    raise ValueError(f"No webhook found for ID: {webhook_id}")

            webhook.process_errors = (
                f"Failed to process webhook (ID: {webhook.id}) due to error [{type(exc).__name__}]: {str(exc)}. "
                "Please investigate and retry if necessary."
            )
            webhook.processed_at = datetime_now()
            await webhook_repo.update_async(webhook)

        except Exception as _exc:
            _LOGGER.exception(
                "Failed to log retry error details or update webhook record."
            )
