from enum import Enum
from pydantic import Field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from .base import (
    EntityBaseModel,
    SoftDeletedEntity,
    AuditableEntity,
    BaseExtendedAttribute,
)
from ...schemas.enums import Visibility, PaymentMethod
from ...core.base import UniqueId


class PaymentStatus(Enum):
    """
    Enum representing the various statuses of a payment.

    Attributes:
        CREATED (int): Payment created, no action yet (value=100).
        AUTHORIZED (int): Payment authorized, awaiting capture (value=101).
        FAILED (int): Payment failed or declined (value=102).
        REFUNDED (int): Payment refunded after capture (value=103).
        CAPTURED (int): Payment captured and completed (value=104).
    """

    CREATED = 100
    AUTHORIZED = 101
    FAILED = 102
    REFUNDED = 103
    CAPTURED = 104

    def to_rzp(self) -> str:
        return {
            PaymentStatus.CREATED: "created",
            PaymentStatus.AUTHORIZED: "authorized",
            PaymentStatus.FAILED: "failed",
            PaymentStatus.REFUNDED: "refunded",
            PaymentStatus.CAPTURED: "captured",
        }.get(self, "")

    @classmethod
    def from_rzp(cls, status: str) -> "PaymentStatus":
        """Convert Razorpay status string to internal PaymentStatus enum."""
        mapping = {
            "created": cls.CREATED,
            "authorized": cls.AUTHORIZED,
            "failed": cls.FAILED,
            "refunded": cls.REFUNDED,
            "captured": cls.CAPTURED,
        }
        return mapping.get(status.lower(), cls.CREATED) if status else cls.CREATED


class PaymentRefundStatus(Enum):
    """
    Enum representing the various refund statuses of a payment.

    Attributes:
        NONE (int): No refund initiated (value=0).
        PARTIAL (int): Partial refund issued (value=100).
        FULL (int): Full refund issued (value=101).
    """

    NONE = 0
    PARTIAL = 100
    FULL = 101

    def to_rzp(self) -> str:
        return {
            PaymentRefundStatus.NONE: "null",
            PaymentRefundStatus.PARTIAL: "partial",
            PaymentRefundStatus.FULL: "full",
        }.get(self, "null")

    @classmethod
    def from_rzp(cls, status: str) -> "PaymentRefundStatus":
        """Convert Razorpay status string to internal PaymentStatus enum."""
        mapping = {"null": cls.NONE, "partial": cls.PARTIAL, "full": cls.FULL}
        return mapping.get(status.lower(), cls.NONE) if status else cls.NONE


class PaymentCardDetail(EntityBaseModel):
    """Represents the details of a payment card."""

    id: UniqueId = Field(..., description="Unique identifier for the card.")
    name: Optional[str] = Field(default=None, description="Name of the card holder.")
    last4: int = Field(..., description="Last 4 digits of the card number.")
    network: Optional[str] = Field(
        default=None, description="Card network (e.g., Visa, Mastercard)."
    )
    type: Optional[str] = Field(
        default=None, description="Card type (e.g., credit, debit, prepaid)."
    )
    issuer: Optional[str] = Field(default=None, description="Card issuer or bank name.")
    emi: Optional[bool] = Field(
        default=None, description="Indicates whether the card supports EMI payments."
    )
    sub_type: Optional[str] = Field(
        default=None, description="Card sub-type (e.g., corporate, personal)."
    )


class PaymentUpiDetail(EntityBaseModel):
    """Contains UPI-specific payment information."""

    vpa: str = Field(
        ..., description="Virtual Payment Address (VPA) used for the UPI transaction."
    )
    payer_account_type: Optional[str] = Field(
        default=None,
        description="Type of the payer's account (e.g., BANK, CC, WALLET).",
    )
    flow: Optional[str] = Field(
        default=None, description="Type of UPI flow used (e.g., COLLECT, INTENT)."
    )


class Payment(SoftDeletedEntity, AuditableEntity):
    """Represents a payment transaction with its details and metadata."""

    __collection__ = "payments"

    order_ids: List[UniqueId] = Field(
        default_factory=list, description="Unique identifier of the associated order."
    )
    gateway_id: UniqueId = Field(
        ..., description="Identifier of the payment gateway used."
    )
    country_id: UniqueId = Field(..., description="Country where the payment was made.")
    user_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the user placing the order."
    )
    currency: str = Field(
        default="INR", description="Currency in which the payment was processed."
    )
    amount: int = Field(
        default=0, description="Total amount paid (in the smallest currency unit)."
    )
    status_id: int = Field(
        default=PaymentStatus.CREATED.value,
        description="Current status of the payment.",
    )
    method_id: int = Field(
        default=PaymentMethod.UNKNOWN.value,
        description="Payment method used (e.g., card, UPI).",
    )
    refund_amount: int = Field(
        default=0, description="Total refunded amount (in the smallest currency unit)."
    )
    refund_status_id: int = Field(
        default=PaymentRefundStatus.NONE.value,
        description="Current refund status of the payment.",
    )
    external_id: Optional[str] = Field(
        default=None, description="External reference ID from the gateway, if any."
    )
    vpa: Optional[str] = Field(
        default=None, description="Virtual Payment Address (VPA) for UPI payments."
    )
    upi_detail: Optional[PaymentUpiDetail] = Field(
        default=None, description="UPI payment details."
    )
    card_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier for the card used."
    )
    card_detail: Optional[PaymentCardDetail] = Field(
        default=None, description="Detailed card information, if available."
    )
    bank: Optional[str] = Field(
        default=None, description="Bank associated with the payment, if applicable."
    )
    wallet: Optional[str] = Field(
        default=None, description="Wallet used for the payment, if applicable."
    )
    acquirer_data: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional data from the payment acquirer."
    )
    error_details: Optional[Dict[str, Any]] = Field(
        default=None, description="Details of any payment errors, if occurred."
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional metadata or context for the payment.",
    )

    @property
    def status(self) -> PaymentStatus:
        """Returns the current payment status as a PaymentStatus enum."""
        return PaymentStatus(self.status_id)

    @status.setter
    def status(self, _status: PaymentStatus):
        """Sets the payment status using a PaymentStatus enum."""
        self.status_id = _status.value

    @property
    def method(self) -> PaymentMethod:
        """Returns the current payment method as a PaymentMethod enum."""
        return PaymentMethod(self.method_id)

    @method.setter
    def method(self, _method: PaymentMethod):
        """Sets the payment method using a PaymentMethod enum."""
        self.method_id = _method.value

    @property
    def refund_status(self) -> PaymentRefundStatus:
        """Returns the current refund status as a PaymentRefundStatus enum."""
        return PaymentRefundStatus(self.refund_status_id)

    @refund_status.setter
    def refund_status(self, _status: PaymentRefundStatus):
        """Sets the refund status using a PaymentRefundStatus enum."""
        self.refund_status_id = _status.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database mapping and reference in the Payment class."""

        ORDER_IDS = "OrderIds"
        GATEWAY_ID = "GatewayId"
        COUNTRY_ID = "CountryId"
        USER_ID = "UserId"
        CURRENCY = "Currency"
        AMOUNT = "Amount"
        STATUS_ID = "StatusId"
        METHOD_ID = "MethodId"
        REFUND_AMOUNT = "RefundAmount"
        REFUND_STATUS_ID = "RefundStatusId"
        EXTERNAL_ID = "ExternalId"
        VPA = "Vpa"
        CARD_ID = "CardId"
        CARD_DETAIL = "CardDetail"
        BANK = "Bank"
        WALLET = "Wallet"
        ACQUIRER_DATA = "AcquirerData"
        ERROR_DETAILS = "ErrorDetails"
        METADATA = "Metadata"


class PaymentEventType(Enum):
    """
    Enum representing different types of payment-related events.

    Attributes:
        PAYMENT_CREATED (int): Payment created in the system (value=100).
        PAYMENT_AUTHORIZED (int): Payment authorized by the gateway (value=101).
        PAYMENT_CAPTURED (int): Payment successfully captured (value=102).
        PAYMENT_FAILED (int): Payment failed or declined (value=103).
        PAYMENT_REFUNDED (int): Payment refunded (value=104).
        CHARGEBACK_RECEIVED (int): Chargeback received from bank (value=400).
        CHARGEBACK_DISPUTED (int): Chargeback disputed by merchant (value=401).
        SETTLEMENT_COMPLETED (int): Payment settlement completed (value=500).
    """

    # Payment-Level Events (100+)
    PAYMENT_CREATED = 100
    PAYMENT_AUTHORIZED = 101
    PAYMENT_CAPTURED = 102
    PAYMENT_FAILED = 103
    PAYMENT_REFUNDED = 104

    # Dispute Events (400+)
    CHARGEBACK_RECEIVED = 400
    CHARGEBACK_DISPUTED = 401

    # Settlement Events (500+)
    SETTLEMENT_COMPLETED = 500


class PaymentEvent(SoftDeletedEntity):
    """Represents an event associated with a payment, including its type, description, visibility, and metadata."""

    __collection__ = "paymentevents"

    type_id: int = Field(
        ..., description="Type of the event as defined in PaymentEventType."
    )
    payment_id: UniqueId = Field(
        ..., description="Unique identifier of the associated payment."
    )
    order_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the associated order, if any."
    )
    description: Optional[str] = Field(
        default=None, description="Short description or message describing the event."
    )
    visibility_id: int = Field(
        default=Visibility.PUBLIC.value,
        description="Visibility of the event (e.g., Internal, Public).",
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional metadata or context for the event.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the event was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user or system that created the event."
    )

    @property
    def type(self) -> PaymentEventType:
        """Gets the current event type as a PaymentEventType enum."""
        return PaymentEventType(self.type_id)

    @type.setter
    def type(self, _type: PaymentEventType):
        """Sets the event type using a PaymentEventType enum."""
        self.type_id = _type.value

    @property
    def visibility(self) -> Visibility:
        """Gets the current visibility status as a Visibility enum."""
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, _visibility: Visibility):
        """Sets the visibility status using a Visibility enum."""
        self.visibility_id = _visibility.value

    class F(SoftDeletedEntity.F):
        """Field constants for database operations or references."""

        PAYMENT_ID = "PaymentId"
        ORDER_ID = "OrderId"
        TYPE_ID = "TypeId"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        METADATA = "Metadata"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"


class PaymentExtendedAttribute(BaseExtendedAttribute):
    """Model representing extended attributes for a payment."""

    __collection__ = "paymentextendedattributes"

    class Keys:
        """Predefined keys for payment extended attributes."""

        pass
