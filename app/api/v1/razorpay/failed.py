from typing import Optional
from pydantic import Field
from logging import getLogger
from ....core.base import UniqueId, BaseCommandHandler
from ....schemas.context import UserContext, RequestContext
from ....schemas.responses import BaseResponse
from ....schemas.commands import BaseCommand

_LOGGER = getLogger(__name__)


class FailedPaymentCommand(BaseCommand):
    gateway_id: UniqueId = Field(..., description="Identifier for the payment gateway.")
    order_id: Optional[str] = Field(
        default=None, description="Optional identifier for the order, if applicable."
    )
    subscription_id: Optional[str] = Field(
        default=None,
        description="Optional identifier for the subscription, if applicable.",
    )


class FailedPaymentResponse(BaseResponse):
    pass


class FailedPaymentCommandHandler(BaseCommandHandler):

    def __init__(
        self,
        user_ctx: UserContext,
        request_ctx: RequestContext,
    ) -> None:
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx

    async def handle(self, command: FailedPaymentCommand) -> FailedPaymentResponse:

        if not self._user_ctx.is_authenticated:
            return FailedPaymentResponse(
                succeeded=False,
                messages=["Authentication required. Please log in to proceed."],
            )
        return FailedPaymentResponse(succeeded=True)
