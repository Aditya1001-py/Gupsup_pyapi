from typing import Optional
from logging import getLogger
from fastapi import HTTPException
from pydantic import Field
from starlette.status import (
    HTTP_404_NOT_FOUND,
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.base import UniqueId, BaseCommandHandler
from ....core.utils import datetime_now
from ....schemas.commands import ByIdCommand
from ....schemas.responses import BaseResponse
from ....schemas.context import UserContext
from ....schemas.enums import Visibility
from ....data.repository import Repository
from ....data.models.subscription import (
    Subscription,
    SubscriptionStatus,
    SubscriptionEvent,
    SubscriptionEventType,
)
from ....helpers.razorpay import IRazorpay


_LOGGER = getLogger(__name__)


class CancelSubscriptionCommand(ByIdCommand):
    """Command to cancel a subscription."""

    reason: Optional[str] = Field(None, description="Reason for cancellation")


class CancelSubscriptionResponse(BaseResponse):
    """Response for cancel subscription command."""

    message: str = Field(..., description="Cancellation confirmation message")


class CancelSubscriptionCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        razorpay: IRazorpay,
        user_ctx: UserContext,
        subscription_repo: Repository[Subscription],
        subscription_event_repo: Repository[SubscriptionEvent],
    ) -> None:
        self._razorpay = razorpay
        self._user_ctx = user_ctx
        self._subscription_repo = subscription_repo
        self._subscription_event_repo = subscription_event_repo

    async def handle(
        self, command: CancelSubscriptionCommand
    ) -> CancelSubscriptionResponse:
        _LOGGER.info("Handling CancelSubscriptionCommand Command: %s", command)

        try:
            subscription = await self._subscription_repo.get_by_id_async(command.id)
            if not subscription or subscription.deleted:
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail=f"Subscription with ID {command.id} not found.",
                )

            if subscription.status == SubscriptionStatus.CANCELLED:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Subscription is already cancelled.",
                )

            if not subscription.gateway_subscription_id:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Subscription does not have a valid gateway subscription ID.",
                )

            rzp_client, _ = await self._razorpay.get_client(
                gateway=subscription.gateway_id,
                include_inactive_gateways=True,
                scan_parent_gateways=True,
            )
            rzp_subscription = rzp_client.subscription.cancel(
                subscription.gateway_subscription_id
            )

            subscription.update_with_rzp(rzp_subscription)
            subscription.updated_at = datetime_now()
            subscription.updated_by = self._user_ctx.id

            event = SubscriptionEvent(
                _id=UniqueId(),
                type_id=SubscriptionEventType.SUBSCRIPTION_CANCELLED.value,
                subscription_id=subscription.id,  # type: ignore
                description=(
                    f"The subscription was cancelled and its status updated to '{subscription.status.name}' "
                    f"by the user. Reason: {command.reason if command.reason else 'No reason provided'}"
                ),
                visibility_id=Visibility.UNLISTED.value,
                created_by=self._user_ctx.id,
            )
            await self._subscription_event_repo.insert_async(event)
            await self._subscription_repo.update_async(subscription)

            return CancelSubscriptionResponse(
                message="Subscription cancelled successfully."
            )

        except HTTPException:
            raise

        except Exception as ex:
            _LOGGER.exception(
                "An error occurred while handling CancelSubscriptionCommand."
            )
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An internal server error occurred while cancelling the subscription.",
                    str(ex),
                ],
            )
