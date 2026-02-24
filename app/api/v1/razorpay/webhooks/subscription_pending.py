from bson import ObjectId
from json import loads as json_loads
from asyncio import sleep
from random import uniform as random_uniform

from .....data.repository import Repository
from .....data.models.gateway import RazorpayWebhook
from .....data.models.subscription import Subscription, SubscriptionNote
from .....helpers.razorpay import IRazorpay
from .....helpers.schemas.razorpay import RazorpaySubscriptionNote
from .....core.logging import get_logger
from .....core.utils import datetime_now
from .....services.locker import ILockerService, LOCK_KEY_PREFIXES
from .....schemas.enums import Visibility
from .....schemas.context import UserContext
from .....container import initialize_container, resolve

_LOGGER = get_logger(__name__)


async def handle_subscription_pending(webhook_id: str):
    container = initialize_container(True)
    await sleep(random_uniform(0.1, 0.5))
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
            raise ValueError("Subscription ID is missing in the Razorpay notes.")

        lock_service = resolve(ILockerService, container)
        lock_key = LOCK_KEY_PREFIXES.get(
            Subscription.__name__.lower(), f"{Subscription.__name__.lower()}:{{}}"
        ).format(f"byid:{rzp_subscription_note.subscription_id}:proccess")

        async with await lock_service.acquire(lock_key, 120):
            subscription_repo = resolve(Repository[Subscription], container)
            subscription = await subscription_repo.get_by_id_async(
                rzp_subscription_note.subscription_id, False
            )
            if not subscription:
                raise ValueError(
                    f"Subscription not found for ID: {rzp_subscription_note.subscription_id}."
                )

            user_ctx = resolve(UserContext, container)
            subscription.update_with_rzp(rzp_subscription)

            subscription_notes = [
                SubscriptionNote(
                    _id=str(ObjectId()),
                    subscription_id=subscription.id,  # type: ignore
                    subscription_status_id=subscription.status_id,
                    title="Subscription Marked as Pending",
                    description=(
                        f"The subscription status was updated to '{subscription.status.name}' "
                        f"via automated webhook event (ID: {webhook.id})."
                    ),
                    visibility_id=Visibility.UNLISTED.value,
                    created_by=user_ctx.id,  # type: ignore
                )
            ]

            subscription.modified_at = datetime_now()
            subscription.modified_by = user_ctx.id

            subscription_note_repo = resolve(Repository[SubscriptionNote], container)
            await subscription_repo.update_async(subscription)
            await subscription_note_repo.insert_bulk_async(subscription_notes)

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
