from pydantic import Field
from typing import Any, Dict, Optional
from json import loads as json_loads
from ....schemas.commands import BaseCommand


class SuccessPaymentCommand(BaseCommand):
    gateway_id: str = Field(..., description="Identifier for the payment gateway.")
    signature: str = Field(
        ...,
        description="Signature for the successful transaction to verify its authenticity.",
    )
    payment_id: str = Field(
        ..., description="Identifier for the payment associated with the transaction."
    )
    order_id: Optional[str] = Field(
        default=None, description="Optional identifier for the order, if applicable."
    )
    subscription_id: Optional[str] = Field(
        default=None,
        description="Optional identifier for the subscription, if applicable.",
    )


class FailedPaymentCommand(BaseCommand):
    order_id: Optional[str] = Field(
        default=None, description="Optional identifier for the order, if applicable."
    )
    subscription_id: Optional[str] = Field(
        default=None,
        description="Optional identifier for the subscription, if applicable.",
    )


class WebhookCommand(BaseCommand):
    """Represents a webhook command with a signed payload for secure processing."""

    payload: str = Field(
        ..., description="Raw JSON string representing the webhook event data."
    )
    event_id: str = Field(
        ...,
        description="Unique identifier for the webhook event, used for tracking and deduplication.",
    )
    signature: str = Field(
        ...,
        description="HMAC signature of the payload, used for verifying the authenticity of the event.",
    )
    payload_obj: Dict[str, Any] = Field(
        default_factory=dict,
        description="Parsed JSON object representing the webhook event data.",
    )

    def model_post_init(self, __context):
        super().model_post_init(__context)

        # Automatically parse the payload string into a dictionary
        if not self.payload_obj and self.payload:
            try:
                self.payload_obj = json_loads(self.payload)
            except Exception as e:
                raise ValueError(f"Invalid JSON in payload: {e}")

