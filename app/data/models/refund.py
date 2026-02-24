from enum import Enum
from pydantic import Field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from .base import SoftDeletedEntity
from ...schemas.enums import Visibility
from ...core.base import UniqueId


class RefundStatus(Enum):
    """Represents the various statuses of a refund process."""

    PENDING = 100  # Refund requested, no action yet
    PROCESSED = 101  # Refund processed successfully
    FAILED = 102  # Refund failed or declined


class RefundSpeed(Enum):
    """Represents the speed or type of refund."""

    NORMAL = 0  # No refund initiated or standard refund
    OPTIMUM = 100  # Partial or optimized refund issued


class Refund(SoftDeletedEntity):
    """Represents a refund transaction with details and metadata."""

    __collection__ = "refunds"

    order_id: UniqueId = Field(..., description="Unique identifier of the associated order.")
    gateway_id: UniqueId = Field(..., description="Identifier of the payment gateway used.")
    country_id: UniqueId = Field(..., description="Country where the payment was made.")
    payment_id: UniqueId = Field(
        ..., description="Unique identifier of the original payment."
    )
    currency: str = Field(
        default="INR", description="Currency in which the refund was processed."
    )
    amount: int = Field(
        default=0, description="Total refund amount (in the smallest currency unit)."
    )
    status_id: int = Field(
        default=RefundStatus.PENDING.value, description="Current status of the refund."
    )
    speed_id: int = Field(
        default=RefundSpeed.NORMAL.value, description="Speed or type of refund issued."
    )
    external_id: Optional[str] = Field(
        default=None, description="External reference ID from the gateway, if any."
    )
    acquirer_data: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional data from the payment acquirer."
    )
    error_details: Optional[Dict[str, Any]] = Field(
        default=None, description="Details of any refund errors, if occurred."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional metadata or context for the refund."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the refund was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created the refund."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the refund was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified the refund."
    )

    @property
    def status(self) -> RefundStatus:
        """Returns the current refund status as a RefundStatus enum."""
        return RefundStatus(self.status_id)

    @status.setter
    def status(self, _status: RefundStatus):
        """Sets the refund status using a RefundStatus enum."""
        self.status_id = _status.value

    @property
    def speed(self) -> RefundSpeed:
        """Returns the current refund speed/type as a RefundSpeed enum."""
        return RefundSpeed(self.speed_id)

    @speed.setter
    def speed(self, _speed: RefundSpeed):
        """Sets the refund speed/type using a RefundSpeed enum."""
        self.speed_id = _speed.value

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database mapping and reference in the Refund class."""

        ORDER_ID = "OrderId"
        GATEWAY_ID = "GatewayId"
        COUNTRY_ID = "CountryId"
        PAYMENT_ID = "PaymentId"
        CURRENCY = "Currency"
        AMOUNT = "Amount"
        STATUS_ID = "StatusId"
        SPEED_ID = "SpeedId"
        EXTERNAL_ID = "ExternalId"
        ACQUIRER_DATA = "AcquirerData"
        ERROR_DETAILS = "ErrorDetails"
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class RefundNote(SoftDeletedEntity):
    """Represents a note associated with a refund, including its status, visibility, and metadata."""

    __collection__ = "refundnotes"

    refund_id: UniqueId = Field(
        ..., description="Unique identifier of the associated refund."
    )
    refund_status_id: int = Field(
        ..., description="Status ID of the refund when the note was created."
    )
    title: str = Field(..., description="Title of the refund note.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the refund note."
    )
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Visibility ID of the note (e.g., Draft, Public).",
    )
    comments: Optional[List[str]] = Field(
        default_factory=list, description="Remarks about the refund note."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional metadata or context for the refund note.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the refund note was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created the note."
    )
    is_active: bool = Field(default=True, description="Whether the note is active.")

    @property
    def refund_status(self) -> RefundStatus:
        """Gets the current refund status as a RefundStatus enum."""
        return RefundStatus(self.refund_status_id)

    @refund_status.setter
    def refund_status(self, _status: RefundStatus):
        """Sets the refund status using a RefundStatus enum."""
        self.refund_status_id = _status.value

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

        REFUND_ID = "RefundId"
        REFUND_STATUS_ID = "RefundStatusId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        COMMENTS = "Comments"
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        IS_ACTIVE = "IsActive"
