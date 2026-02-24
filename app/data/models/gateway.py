from enum import IntEnum
from pydantic import Field
from typing import List, Optional
from datetime import datetime, timezone
from .base import SoftDeletedEntity
from ...core.base import UniqueId


class PaymentGatewayType(IntEnum):
    """Defines the types of payment gateways supported."""

    UNKNOWN = 0
    RAZORPAY = 100


class PaymentGateway(SoftDeletedEntity):
    """Model representing payment gateway."""

    __collection__ = "paymentgateways"

    type_id: int = Field(
        default=PaymentGatewayType.UNKNOWN.value, description="Type of payment gateway."
    )
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Optional identifier for a parent payment gateway."
    )
    title: str = Field(..., description="Title of the payment gateway.")
    description: Optional[str] = Field(
        default=None, description="Optional description for the payment gateway."
    )
    api_key: str = Field(
        ...,
        description="API key for authenticating with the payment gateway (non-changeable).",
    )
    api_secret: str = Field(
        ...,
        description="API secret for authenticating with the payment gateway (non-changeable).",
    )
    webhook_url: Optional[str] = Field(
        default=None, description="URL for webhook notifications."
    )
    webhook_events: Optional[List[str]] = Field(
        default=None, description="List of events supported by the webhook."
    )
    webhook_secret: Optional[str] = Field(
        default=None,
        description="Secret key for securing webhook events (non-changeable if set).",
    )
    currency_supported: List[str] = Field(
        default_factory=list, description="List of supported currency codes."
    )
    allow_stakes: bool = Field(
        default=False,
        description="Indicates if stakes or special betting features are allowed.",
    )
    expired_at: Optional[datetime] = Field(
        default=None,
        description="Optional timestamp for expiration of the payment gateway.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the record was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created this record."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the record was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this record.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the payment gateway is active."
    )

    @property
    def gateway_type(self) -> PaymentGatewayType:
        return PaymentGatewayType(self.type_id)

    @gateway_type.setter
    def gateway_type(self, _type: PaymentGatewayType):
        self.type_id = _type.value

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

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
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class RazorpayWebhook(SoftDeletedEntity):
    """Model representing a Razorpay webhook event."""

    __collection__ = "razorpaywebhooks"

    gateway_id: UniqueId = Field(
        ..., description="Identifier for the Razorpay payment gateway."
    )
    event_id: str = Field(..., description="Unique identifier for the webhook event.")
    event_name: str = Field(
        ..., description="Name of the Razorpay event (e.g., 'payment.success')."
    )
    payload: str = Field(
        ..., description="JSON payload received with the webhook event."
    )
    signature: str = Field(..., description="HMAC signature of the webhook event.")
    signature_verified: bool = Field(
        default=False,
        description="Indicates whether the webhook signature has been verified.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the record was created.",
    )
    is_processed: bool = Field(
        default=False,
        description="Indicates whether the webhook event has been processed.",
    )
    processed_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the event was processed."
    )
    process_errors: Optional[str] = Field(
        default=None, description="Error details if any occurred during processing."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        GATEWAY_ID = "GatewayId"
        EVENT_ID = "EventId"
        EVENT_NAME = "EventName"
        PAYLOAD = "Payload"
        SIGNATURE = "Signature"
        SIGNATURE_VERIFIED = "SignatureVerified"
        CREATED_AT = "CreatedAt"
        IS_PROCESSED = "IsProcessed"
        PROCESSED_AT = "ProcessedAt"
        PROCESS_ERRORS = "ProcessErrors"
