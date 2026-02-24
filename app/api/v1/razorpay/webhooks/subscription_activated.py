from bson import ObjectId
from json import loads as json_loads
from datetime import timedelta

from .....core.base import UniqueId
from .....data.repository import Repository
from .....data.models.gateway import RazorpayWebhook
from .....data.models.enrollment import Enrollment, EnrollmentStatus, EnrollmentNote
from .....data.models.subscription import Subscription, SubscriptionNote, SubscriptionStatus
from .....data.models.user import UserExtendedAttribute
from .....data.models.product import Product, ProductPlan
from .....helpers.razorpay import IRazorpay
from .....helpers.mixpanel import IMixpanelClient, MixpanelEvents
from .....helpers.schemas.razorpay import RazorpaySubscriptionNote
from .....core.logging import get_logger
from .....core.utils import datetime_now, sleep_random_async
from .....services.locker import ILockerService, LOCK_KEY_PREFIXES
from .....schemas.enums import Visibility
from .....schemas.context import UserContext
from .....container import initialize_container, resolve

_LOGGER = get_logger(__name__)


async def handle_subscription_activated(webhook_id: str):
    await sleep_random_async(12)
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
                gateway=str(webhook.gateway_id),
            )
            if not verified or not payment_gateway:
                raise RuntimeError("Webhook signature verification failed.")
            webhook.gateway_id = payment_gateway.id  # type: ignore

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
            enrollment = enrollment_repo.to_entity(enrollment)
            if not enrollment:
                raise ValueError(
                    f"No active enrollment found for subscription ID: {subscription.id}. "
                    f"This may be due to delayed consistency. Webhook handling failed."
                )

            user_ctx = resolve(UserContext, container)
            subscription.update_with_rzp(rzp_subscription)
            if subscription.status != SubscriptionStatus.ACTIVE:
                raise RuntimeError(
                    f"Subscription status is '{subscription.status.name}', expected 'ACTIVE'. "
                    "Please verify the subscription and try processing again."
                )

            subscription_notes = [
                SubscriptionNote(
                    _id=str(ObjectId()),
                    subscription_id=subscription.id,  # type: ignore
                    subscription_status_id=subscription.status_id,
                    title="Subscription Activated",
                    description=(
                        f"Subscription status updated to {subscription.status.name}. "
                        f"Triggered via webhook event (ID: {webhook.id})."
                    ),
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=user_ctx.id,  # type: ignore
                )
            ]

            enrollment_notes = [
                EnrollmentNote(
                    _id=str(ObjectId()),
                    enrollment_id=enrollment.id,  # type: ignore
                    enrollment_status_id=enrollment.status_id,
                    title="Enrollment moved to active",
                    description=(
                        f"Enrollment status changed to active starting from "
                        f"{enrollment.started_at.isoformat()}, following the completion of the trial period. "
                        f"Trial lasted {subscription.trial_validity} day(s). "
                        f"Triggered via webhook event (Webhook ID: {webhook.id})."
                    ),
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=user_ctx.id,  # type: ignore
                )
            ]

            enrollment.status = EnrollmentStatus.ACTIVE
            started_at = subscription.current_started_at or subscription.started_at
            enrollment.expired_at = (
                started_at + timedelta(days=subscription.validity)
                if started_at is not None
                else None
            )
            enrollment.buffer_expired_at = (
                enrollment.expired_at + timedelta(days=subscription.buffer_validity)
                if enrollment.expired_at and subscription.buffer_validity
                else None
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

            product_repo = resolve(Repository[Product], container)
            product_entity = await product_repo.get_by_id_async(subscription.product_id)

            plan_repo = resolve(Repository[ProductPlan], container)
            plan_ids = list(
                filter(None, [subscription.plan_id, subscription.trial_plan_id])
            )
            plans = await plan_repo.get_by_ids_async(plan_ids)

            plan_entity = next((x for x in plans if x.id == subscription.plan_id), None)
            trial_plan_entity = next(
                (x for x in plans if x.id == subscription.trial_plan_id), None
            )
            activated_props = {
                "subscription_id": subscription.id,
                "subscription_status": subscription.status.name,
                "product_id": subscription.product_id,
                "product_title": product_entity.title if product_entity else None,
                "plan_id": subscription.plan_id,
                "plan_title": plan_entity.title if plan_entity else None,
                "pricing_id": subscription.pricing_id,
                "has_trial": subscription.has_trial,
                "trial_plan_id": subscription.trial_plan_id,
                "trial_plan_title": (
                    trial_plan_entity.title if trial_plan_entity else None
                ),
                "trial_pricing_id": subscription.trial_pricing_id,
            }
            activated_props = {
                k: v for k, v in activated_props.items() if v is not None
            }
            mixpanel.track(MixpanelEvents.SUBSCRIPTION_ACTIVATED, activated_props)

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
            webhook_repo = resolve(Repository[RazorpayWebhook], container)
            webhook = locals().get("webhook")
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

        except Exception:
            _LOGGER.exception(
                "Failed to log retry error details or update webhook record."
            )
