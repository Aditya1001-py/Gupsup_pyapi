from typing import Optional
from pydantic import BaseModel, Field


class SendResult(BaseModel):
    """Result of sending a notification via Firebase."""

    success: bool = Field(..., description="Indicates if the send was successful.")
    message_id: Optional[str] = Field(
        default=None, description="The message ID returned by Firebase."
    )
    is_permanent_failure: Optional[bool] = Field(
        default=None, description="Indicates if the failure is permanent."
    )
    exception: Optional[str] = Field(
        default=None, description="Error message if the send failed."
    )
