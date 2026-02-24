from enum import Enum
from pydantic import Field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from .base import EntityBaseModel, SoftDeletedEntity
from ...schemas.enums import Visibility
from ...schemas.enums import PaymentMethod
from ...core.base import UniqueId


class PaymentStatus(Enum):
    """Represents the various statuses of a payment."""

    CREATED = 100  # Payment created, no action yet
    AUTHORIZED = 101  # Payment authorized, awaiting capture
    FAILED = 102  # Payment failed or declined
    REFUNDED = 103  # Payment refunded after capture
    CAPTURED = 104  # Payment captured and completed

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
    """Represents the various refund statuses of a payment."""

    NONE = 0  # No refund initiated
    PARTIAL = 100  # Partial refund issued
    FULL = 101  # Full refund issued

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


class Payment(SoftDeletedEntity):
    """Represents a payment transaction with its details and metadata."""

    __collection__ = "payments"

    order_ids: List[UniqueId] = Field(
        default_factory=list, description="Unique identifier of the associated order."
    )
    gateway_id: UniqueId = Field(..., description="Identifier of the payment gateway used.")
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
    extras: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional metadata or context for the payment."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the payment was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created the payment."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the payment was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified the payment.",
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

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database mapping and reference in the Payment class."""

        ORDER_IDS = "OrderIds"
        GATEWAY_ID = "GatewayId"
        COUNTRY_ID = "CountryId"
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
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class PaymentNote(SoftDeletedEntity):
    """Represents a note associated with a payment, including its status, visibility, and metadata."""

    __collection__ = "paymentnotes"

    order_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the associated order."
    )
    payment_id: UniqueId = Field(
        ..., description="Unique identifier of the associated payment."
    )
    payment_status_id: int = Field(
        ..., description="Status ID of the payment when the note was created."
    )
    title: str = Field(..., description="Title of the payment note.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the payment note."
    )
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Visibility ID of the note (e.g., Draft, Public).",
    )
    comments: Optional[List[str]] = Field(
        default_factory=list, description="Remarks about the payment note."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional metadata or context for the payment note.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the payment note was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created the note."
    )
    is_active: bool = Field(default=True, description="Whether the note is active.")

    @property
    def payment_status(self) -> PaymentStatus:
        """Gets the current payment status as a PaymentStatus enum."""
        return PaymentStatus(self.payment_status_id)

    @payment_status.setter
    def payment_status(self, _status: PaymentStatus):
        """Sets the payment status using a PaymentStatus enum."""
        self.payment_status_id = _status.value

    @property
    def visibility(self) -> Visibility:
        """Gets the current visibility status as a Visibility enum."""
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, _visibility: Visibility):
        """Sets the visibility status using a Visibility enum."""
        self.visibility_id = _visibility.value

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        ORDER_ID = "OrderId"
        PAYMENT_ID = "PaymentId"
        PAYMENT_STATUS_ID = "PaymentStatusId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        COMMENTS = "Comments"
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        IS_ACTIVE = "IsActive"
