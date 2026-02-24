from bson import ObjectId
from pprint import pformat
from json import loads as json_loads
from typing import List
from datetime import datetime, timedelta, timezone

from .....data.repository import Repository
from .....data.models.product import Product, ProductPlan, ProductPrice
from .....data.models.gateway import RazorpayWebhook
from .....data.models.enrollment import (
    Enrollment,
    EnrollmentStatus,
    EnrollmentNote,
    EnrollmentMode,
)
from .....data.models.subscription import Subscription, SubscriptionNote, SubscriptionStatus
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
from .....helpers.schemas.razorpay import (
    RazorpaySubscriptionNote,
    RazorpaySubscriptionPaymentNote,
)
from .....core.logging import get_logger
from .....core.utils import (
    parse_bool,
    datetime_now,
    run_catching_async,
    sleep_random_async,
)
from .....services.locker import ILockerService, LOCK_KEY_PREFIXES
from .....schemas.enums import ModeOfPayment, TaxType
from .....schemas.enums import Visibility
from .....schemas.context import UserContext
from .....container import initialize_container, resolve

_LOGGER = get_logger(__name__)


async def handle_subscription_authenticated(webhook_id: str):
    await sleep_random_async(5)
    container = initialize_container(True)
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
        rzp_subscription_id = (
            webhook_payload.get("payload", {})
            .get("subscription", {})
            .get("entity", {})
            .get("id")
        )
        if not rzp_subscription_id:
            raise ValueError(
                "Razorpay subscription ID is missing in the webhook payload."
            )

        # Use existing client if available, otherwise resolve from webhook
        rzp_client, payment_gateway = await razorpay.get_client(
            scan_parent_gateways=False,
            include_inactive_gateways=False,
            gateway=locals().get("payment_gateway", webhook.gateway_id),
        )

        rzp_subscription = rzp_client.subscription.fetch(rzp_subscription_id)  # type: ignore
        rzp_subscription_note = RazorpaySubscriptionNote.from_rzp_notes(
            rzp_subscription.get("notes", {})
        )
        if not rzp_subscription_note:
            raise ValueError("Failed to parse Razorpay subscription notes.")

        mixpanel = resolve(IMixpanelClient, container)
        mixpanel.identify(str(rzp_subscription_note.user_id))

        lock_service = resolve(ILockerService, container)
        lock_key = LOCK_KEY_PREFIXES.get(
            Subscription.__name__.lower(), f"{Subscription.__name__.lower()}:{{}}"
        ).format(f"byid:{rzp_subscription_note.subscription_id}:proccess")

        async with await lock_service.acquire(lock_key, 60):
            subscription_repo = resolve(Repository[Subscription], container)
            if not (
                subscription := await subscription_repo.get_by_id_async(
                    rzp_subscription_note.subscription_id, False
                )
            ):
                raise ValueError(
                    f"Subscription not found for ID: {rzp_subscription_note.subscription_id}."
                )

            if subscription.status == SubscriptionStatus.AUTHENTICATED:
                raise RuntimeError("Subscription is already authenticated.")

            enrollment_repo = resolve(Repository[Enrollment], container)
            enrollment_note_repo = resolve(Repository[EnrollmentNote], container)
            enrollment = await enrollment_repo.get_async_collection().find_one(
                {
                    Enrollment.Fields.SUBSCRIPTION_ID: subscription.id,
                    Enrollment.Fields.DELETED: False,
                    Enrollment.Fields.IS_ACTIVE: True,
                }
            )
            enrollment = enrollment_repo.to_entity(enrollment)

            user_ctx = resolve(UserContext, container)
            subscription.update_with_rzp(rzp_subscription)

            if not enrollment:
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

                _LOGGER.debug("Product Pipeline: %s", pformat(pipeline))
                product_repo = resolve(Repository[Product], container)
                cursor = product_repo.get_async_collection().aggregate(pipeline)

                entity = next(iter(await cursor.to_list(None)), None)
                if not (product_entity := product_repo.to_entity(entity)):
                    raise ValueError(
                        f"Product not found for ID: {subscription.product_id}."
                    )

                plan_repo = resolve(Repository[ProductPlan], container)
                if not (
                    plan_entities := [
                        _it
                        for x in (entity.get("plans", []) if entity else [])
                        if (_it := plan_repo.to_entity(x)) is not None
                    ]
                ):
                    raise ValueError(
                        "No plans found for the given ID(s). Please verify the plan ID(s) provided."
                    )

                price_entities: List[ProductPrice] = []
                if entity and (entities := entity.get("prices", [])):
                    price_repo = resolve(Repository[ProductPrice], container)
                    price_entities = [
                        _it for x in entities if (_it := price_repo.to_entity(x))
                    ]

                if not (
                    plan_entity := next(
                        (x for x in plan_entities if x.id == subscription.plan_id), None
                    )
                ):
                    raise ValueError(
                        f"Plan with ID '{subscription.plan_id}' not found or is invalid."
                    )

                price_entity = next(
                    (x for x in price_entities if x.id == subscription.pricing_id), None
                )
                if subscription.has_auth_payment:
                    rzp_invoices = (
                        rzp_client.invoice.all(  # type: ignore
                            {"subscription_id": rzp_subscription_id, "status": "paid"}
                        ).get("items")
                        or []
                    )
                    if not (
                        rzp_auth_payment := next(
                            (
                                _pay
                                for it in rzp_invoices
                                if (_pid := it.get("payment_id"))
                                and (_pay := rzp_client.payment.fetch(_pid))  # type: ignore
                                and (
                                    _notes := RazorpaySubscriptionPaymentNote.from_rzp_notes(
                                        _pay.get("notes", {})
                                    )
                                )
                                and _notes.is_auth_payment
                            ),
                            None,
                        )
                    ):
                        raise ValueError(
                            f"No valid invoices or authenticated payments found on the Razorpay server "
                            f"for subscription ID '{rzp_subscription_id}'."
                        )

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
                        gateway_order_id=rzp_auth_payment.get("order_id"),
                        gateway_fee_amount=int(rzp_auth_payment.get("fee") or 0)
                        or None,
                        gateway_tax_amount=int(rzp_auth_payment.get("tax") or 0)
                        or None,
                        is_paid=True,
                        closed_at=datetime.now(timezone.utc),
                        created_by=user_ctx.id,  # type: ignore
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

                    if sale_price != int(rzp_auth_payment.get("amount", 0)):
                        raise ValueError(
                            f"Mismatch in sale price: expected {sale_price}, but "
                            f"got {rzp_auth_payment.get('amount', 0)} from authorized payment."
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
                                f"Order record created as part of subscription authentication flow "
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
                        currency=rzp_auth_payment.get("currency", "INR"),
                        amount=int(rzp_auth_payment.get("amount", 0)),
                        refund_amount=int(rzp_auth_payment.get("amount_refunded", 0)),
                        status_id=PaymentStatus.from_rzp(
                            rzp_auth_payment.get("status")
                        ).value,
                        refund_status_id=PaymentRefundStatus.from_rzp(
                            rzp_auth_payment.get("refund_status")
                        ).value,
                        external_id=rzp_auth_payment.get("id"),
                        method_id=PaymentMethod.from_rzp(
                            rzp_auth_payment.get("method")
                        ).value,
                        vpa=rzp_auth_payment.get("vpa"),
                        card_id=rzp_auth_payment.get("card_id"),
                        wallet=rzp_auth_payment.get("wallet"),
                        created_by=user_ctx.id,  # type: ignore
                    )

                    if payment.method == PaymentMethod.CARD:
                        if pcard := rzp_auth_payment.get("card"):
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
                        if pupi := rzp_auth_payment.get("upi"):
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

                    order_repo = resolve(Repository[Order], container)
                    order_item_repo = resolve(Repository[OrderItem], container)
                    order_note_repo = resolve(Repository[OrderNote], container)
                    payment_repo = resolve(Repository[Payment], container)
                    payment_note_repo = resolve(Repository[PaymentNote], container)

                    try:
                        await order_repo.insert_async(order)
                        await order_item_repo.insert_async(order_item)
                        await order_note_repo.insert_bulk_async(order_notes)
                        await payment_repo.insert_async(payment)
                        await payment_note_repo.insert_bulk_async(payment_notes)
                        mixpanel.add_transaction(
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
                        items = [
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
                        ]

                        for delete_fn, arg in items:
                            await run_catching_async(
                                delete_fn,
                                arg,
                                True,
                                logger=_LOGGER,
                            )

                        raise exc

                enrollment = Enrollment(
                    _id=str(ObjectId()),
                    user_id=subscription.user_id,
                    subscription_id=subscription.id,
                    country_id=subscription.country_id,
                    product_type_id=subscription.product_type_id,
                    product_id=subscription.product_id,
                    title=plan_entity.title,
                    description=plan_entity.description,
                    started_at=subscription.started_at or datetime_now(),
                    mode_id=EnrollmentMode.GATEWAY.value,
                    status_id=EnrollmentStatus.UNDER_REVIEW.value,
                    created_by=user_ctx.id,  # type: ignore
                )

                enrollment_notes = [
                    EnrollmentNote(
                        _id=str(ObjectId()),
                        title="Enrollment Created via Webhook",
                        description=(
                            f"Enrollment record created automatically upon receiving Razorpay webhook event "
                            f"(ID: {webhook.id})."
                        ),
                        enrollment_id=enrollment.id,  # type: ignore
                        enrollment_status_id=enrollment.status_id,
                        visibility_id=Visibility.UNLISTED.value,
                        created_by=user_ctx.id,  # type: ignore
                        extras={"InitialStatus": enrollment.status.name},
                    )
                ]

                try:
                    await enrollment_repo.insert_async(enrollment)
                    await enrollment_note_repo.insert_bulk_async(enrollment_notes)
                except Exception as exc:
                    _LOGGER.exception(
                        "An error occurred while creating enrollment (ID: %s) and related notes (Count: %d)",
                        enrollment.id,
                        len(enrollment_notes),
                    )
                    items = [
                        ("order", "order_repo", lambda x: x.id, "delete_by_id_async"),
                        (
                            "order_item",
                            "order_item_repo",
                            lambda x: x.id,
                            "delete_by_id_async",
                        ),
                        (
                            "order_notes",
                            "order_note_repo",
                            lambda x: [note.id for note in x],
                            "delete_by_ids_async",
                        ),
                        (
                            "payment",
                            "payment_repo",
                            lambda x: x.id,
                            "delete_by_id_async",
                        ),
                        (
                            "payment_notes",
                            "payment_note_repo",
                            lambda x: [note.id for note in x],
                            "delete_by_ids_async",
                        ),
                        (
                            "enrollment",
                            "enrollment_repo",
                            lambda x: x.id,
                            "delete_by_id_async",
                        ),
                        (
                            "enrollment_notes",
                            "enrollment_note_repo",
                            lambda x: [note.id for note in x],
                            "delete_by_ids_async",
                        ),
                    ]

                    for obj_name, repo_name, get_ids, method_name in items:
                        obj = locals().get(obj_name)
                        repo = locals().get(repo_name)

                        if obj and repo:
                            delete_fn = getattr(repo, method_name)
                            await run_catching_async(
                                delete_fn,
                                get_ids(obj),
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
                mixpanel.track(MixpanelEvents.ENROLLMENT_ADDED, enrollment_added_props)

            enrollment_notes = []
            subscription_notes = [
                SubscriptionNote(
                    _id=str(ObjectId()),
                    subscription_id=subscription.id,  # type: ignore
                    subscription_status_id=subscription.status_id,
                    title="Subscription Authenticated",
                    description=(
                        f"Subscription status updated to {subscription.status.name}. "
                        f"Triggered via webhook event (ID: {webhook.id})."
                    ),
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=user_ctx.id,  # type: ignore
                )
            ]
            if subscription.has_trial:
                enrollment.status = EnrollmentStatus.TRIAL
                enrollment.started_at = datetime_now()
                enrollment.expired_at = datetime_now() + timedelta(
                    days=subscription.trial_validity or 1
                )

                enrollment_notes.append(
                    EnrollmentNote(
                        _id=str(ObjectId()),
                        enrollment_id=enrollment.id,  # type: ignore
                        enrollment_status_id=EnrollmentStatus.TRIAL.value,
                        title="Enrollment moved to Trial Period",
                        description=(
                            f"Enrollment status updated to TRIAL period starting {enrollment.started_at.isoformat()}. "
                            f"Trial valid for {subscription.trial_validity} days. "
                            f"Triggered via webhook event (ID: {webhook.id})."
                        ),
                        visibility_id=Visibility.UNLISTED.value,
                        created_by=user_ctx.id,  # type: ignore
                        extras={"TrialValidityDays": subscription.trial_validity},
                    )
                )
            else:
                enrollment_status = EnrollmentStatus.PENDING_PAYMENT
                if subscription.status == SubscriptionStatus.ACTIVE:
                    enrollment_status = EnrollmentStatus.ACTIVE

                enrollment.status = enrollment_status
                if subscription.started_at:
                    enrollment.expired_at = subscription.started_at + timedelta(
                        days=subscription.validity
                    )
                    enrollment.buffer_expired_at = (
                        enrollment.expired_at
                        + timedelta(days=subscription.buffer_validity)
                        if subscription.buffer_validity
                        else None
                    )

                enrollment_notes.append(
                    EnrollmentNote(
                        _id=str(ObjectId()),
                        enrollment_id=enrollment.id,  # type: ignore
                        enrollment_status_id=enrollment.status_id,
                        title="Enrollment Pending Payment",
                        description=(
                            f"Enrollment status updated to {enrollment.status.name}. "
                            f"Triggered via webhook event (ID: {webhook.id})."
                        ).strip(),
                        visibility_id=Visibility.UNLISTED.value,
                        created_by=user_ctx.id,  # type: ignore
                        extras={
                            "StartedAt": enrollment.started_at,
                            "ExpiredAt": enrollment.expired_at,
                            "BufferExpiredAt": enrollment.buffer_expired_at,
                        },
                    )
                )

            enrollment.modified_at = datetime_now()
            enrollment.modified_by = user_ctx.id
            subscription.modified_at = datetime_now()
            subscription.modified_by = user_ctx.id

            subscription_note_repo = resolve(Repository[SubscriptionNote], container)
            await enrollment_repo.update_async(enrollment)
            await enrollment_note_repo.insert_bulk_async(enrollment_notes)
            await subscription_repo.update_async(subscription)
            await subscription_note_repo.insert_bulk_async(subscription_notes)

            enrollment_modified_props = {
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
            enrollment_modified_props = {
                k: v for k, v in enrollment_modified_props.items() if v is not None
            }
            mixpanel.track(
                MixpanelEvents.ENROLLMENT_MODIFIED, enrollment_modified_props
            )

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

        webhook.is_processed = True
        webhook.processed_at = datetime_now()
        await webhook_repo.update_async(webhook)

    except Exception as exc:
        _LOGGER.exception(f"Error while processing Razorpay webhook ID: {webhook_id}")

        try:
            webhook = locals().get("webhook")
            webhook_repo = resolve(Repository[RazorpayWebhook], container)
            if not webhook:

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
