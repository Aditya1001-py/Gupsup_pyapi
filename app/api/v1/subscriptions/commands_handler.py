from bson import ObjectId
from fastapi import HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....data.models.subscription import (
    Subscription,
    SubscriptionStatus,
    SubscriptionNote,
    SubscriptionExtendedAttribute,
)
from ....data.repository import Repository
from ....helpers.razorpay import IRazorpay
from ....schemas.responses import MessageResponse
from ....core.base import BaseCommandHandler
from ....core.logging import get_logger
from ....core.utils import datetime_now
from ....schemas.enums import Visibility
from ....schemas.context import UserContext
from .commands import CancelSubscriptionCommand


_LOGGER = get_logger(__name__)


class CancelSubscriptionCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        razorpay: IRazorpay,
        user_ctx : UserContext,
        subscription_repo: Repository[Subscription],
        subscription_note_repo: Repository[SubscriptionNote],
        subscription_attr_repo: Repository[SubscriptionExtendedAttribute],
    ) -> None:
        self._razorpay = razorpay
        self.user_ctx = user_ctx
        self._subscription_repo = subscription_repo
        self._subscription_note_repo = subscription_note_repo
        self._subscription_attr_repo = subscription_attr_repo

    async def handle(self, command: CancelSubscriptionCommand) -> MessageResponse:
        try:

            pipeline = [
                {
                    "$match": {
                        Subscription.Fields.ID: command.id,
                        Subscription.Fields.DELETED: False,
                    }
                },
                {
                    "$lookup": {
                        "from": SubscriptionExtendedAttribute.__collection__,
                        "localField": Subscription.Fields.ID,
                        "foreignField": SubscriptionExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    SubscriptionExtendedAttribute.Fields.IS_ACTIVE: True,
                                    SubscriptionExtendedAttribute.Fields.KEY: SubscriptionExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_ID,
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                },
            ]

            cursor = self._subscription_repo.get_async_collection().aggregate(pipeline)
            entity = next(iter(await cursor.to_list(length=1)), None)
            print(entity)
            subscription = self._subscription_repo.to_entity(entity)
            if not subscription or subscription.status == SubscriptionStatus.CANCELLED:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Subscription not found or already cancelled.",
                )

            attributes = [self._subscription_attr_repo.to_entity(x)  for x in  entity.get("attributes", [])]
            razorpay_subscription_id = next(
                (
                    attr.text
                    for attr in attributes
                    if attr.key
                    == SubscriptionExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_ID
                ),
                None,
            )
            if not razorpay_subscription_id:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="Razorpay subscription ID not found.",
                )

            rzp_client, _ = await self._razorpay.get_client(
                gateway=subscription.gateway_id,
                include_inactive_gateways=True,
                scan_parent_gateways=True,
            )
            rzp_subscription = rzp_client.subscription.cancel(razorpay_subscription_id)
            
            subscription.update_with_rzp(rzp_subscription)
            subscription.modified_at = datetime_now()
            subscription.modified_by = self.user_ctx.identity
            
            note = SubscriptionNote(
                _id=str(ObjectId()),
                subscription_id=subscription.id,  # type: ignore
                subscription_status_id=subscription.status_id,
                title="Subscription Cancelled By User",
                description=(
                    f"The subscription was cancelled and its status updated to '{subscription.status.name}' "
                    f"by the user."
                ),
                remarks=[command.reason] if command.reason else ["No reason provided"],
                visibility_id=Visibility.UNLISTED.value,
                created_by=self.user_ctx.identity
            )
            await self._subscription_note_repo.insert_async(note)
            await self._subscription_repo.update_async(subscription)
            return MessageResponse(messages=["Subscription cancelled successfully."])
            
        except HTTPException as http_ex:
            raise http_ex

        except Exception as ex:
            _LOGGER.exception("Error cancelling subscription")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(ex),
            )
