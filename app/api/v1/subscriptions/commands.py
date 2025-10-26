from typing import Optional
from pydantic import Field
from ....schemas.commands import ByIdCommand

class CancelSubscriptionCommand(ByIdCommand):
    """Command to cancel a subscription."""

    reason: Optional[str] = Field(None, description="Reason for cancellation")
    