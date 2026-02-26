from enum import Enum
from typing import List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, AuditableEntity
from ...core.base import UniqueId


class PaymentGatewayType(Enum):
    """
    Enum representing different types of payment gateways.

    Attributes:
        RAZORPAY (int): Razorpay payment gateway (value=100).
    """

    RAZORPAY = 100


class PaymentGateway(SoftDeletedEntity, AuditableEntity):
    """Model representing a payment gateway configuration for processing payments."""

    __collection__ = "paymentgateways"

    type_id: int = Field(
        default=PaymentGatewayType.RAZORPAY.value,
        description="Payment gateway type identifier.",
    )
    parent_id: Optional[UniqueId] = Field(
        default=None,
        description="Parent payment gateway ID for hierarchical gateway configurations.",
    )
    title: str = Field(..., description="Name or title of the payment gateway.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the payment gateway."
    )
    api_key: str = Field(
        ...,
        description="API key for authenticating with the payment gateway.",
    )
    api_secret: str = Field(
        ...,
        description="API secret for authenticating with the payment gateway.",
    )
    webhook_url: Optional[str] = Field(
        default=None, description="Webhook endpoint URL for receiving payment events."
    )
    webhook_events: Optional[List[str]] = Field(
        default=None, description="List of webhook event types subscribed to."
    )
    webhook_secret: Optional[str] = Field(
        default=None,
        description="Secret key for validating webhook signatures.",
    )
    currency_supported: List[str] = Field(
        default_factory=list,
        description="List of supported currency codes (e.g., INR, USD).",
    )
    allow_stakes: bool = Field(
        default=False,
        description="Indicates whether payment processing is enabled for this gateway.",
    )
    expired_at: Optional[datetime] = Field(
        default=None,
        description="Expiration timestamp for the payment gateway configuration.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the payment gateway is active."
    )

    @property
    def gateway_type(self) -> PaymentGatewayType:
        """Returns the payment gateway type as a PaymentGatewayType enum."""
        return PaymentGatewayType(self.type_id)

    @gateway_type.setter
    def gateway_type(self, _type: PaymentGatewayType):
        """Sets the payment gateway type using a PaymentGatewayType enum."""
        self.type_id = _type.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations and queries."""

        TYPE_ID = "TypeId"
        PARENT_ID = "ParentId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        API_KEY = "ApiKey"
        API_SECRET = "ApiSecret"
        WEBHOOK_URL = "WebhookUrl"
        WEBHOOK_EVENTS = "WebhookEvents"
        WEBHOOK_SECRET = "WebhookSecret"
        CURRENCY_SUPPORTED = "CurrencySupported"
        ALLOW_STAKES = "AllowStakes"
        EXPIRED_AT = "ExpiredAt"
        IS_ACTIVE = "IsActive"


class RazorpayWebhook(SoftDeletedEntity):
    """Model representing a Razorpay webhook event for payment notifications."""

    __collection__ = "razorpaywebhooks"

    gateway_id: UniqueId = Field(
        ..., description="Payment gateway ID associated with this webhook event."
    )
    event_id: str = Field(
        ..., description="Unique event identifier provided by Razorpay."
    )
    event_name: str = Field(
        ..., description="Event type name (e.g., payment.captured, payment.failed)."
    )
    payload: str = Field(
        ..., description="JSON payload containing the complete webhook event data."
    )
    signature: str = Field(
        ..., description="HMAC SHA256 signature for webhook verification."
    )
    signature_verified: bool = Field(
        default=False,
        description="Indicates if the webhook signature has been successfully verified.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the webhook event was received.",
    )
    updated_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the webhook record was last updated."
    )
    is_processed: bool = Field(
        default=False,
        description="Indicates if the webhook event has been processed.",
    )
    processed_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the webhook event was processed."
    )
    process_logs: Optional[List[str]] = Field(
        default=None,
        description="Log messages and errors encountered during webhook processing.",
    )

    class F(SoftDeletedEntity.F):
        """Field constants for database operations and queries."""

        GATEWAY_ID = "GatewayId"
        EVENT_ID = "EventId"
        EVENT_NAME = "EventName"
        PAYLOAD = "Payload"
        SIGNATURE = "Signature"
        SIGNATURE_VERIFIED = "SignatureVerified"
        CREATED_AT = "CreatedAt"
        UPDATED_AT = "UpdatedAt"
        IS_PROCESSED = "IsProcessed"
        PROCESSED_AT = "ProcessedAt"
        PROCESS_LOGS = "ProcessLogs"
