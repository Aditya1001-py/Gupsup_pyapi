from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity
from ...schemas.enums import Visibility
from .product import ProductType
from ...core.base import UniqueId


class EnrollmentStatus(Enum):
    """Subscription status codes."""

    UNKNOWN = 0  # Undefined or unknown.
    TRIAL = 100  # Trial period.
    ACTIVE = 101  # Active subscription.
    SUSPENDED = 102  # Temporarily suspended.
    PENDING_PAYMENT = 103  # Awaiting payment.
    UNDER_REVIEW = 104  # Under manual review.
    CANCELLED = 105  # Permanently cancelled.
    EXPIRED = 107  # Subscription expired.


class EnrollmentMode(Enum):
    """Subscription modes."""

    UNKNOWN = 0  # Undefined or unknown mode.
    GATEWAY = 101  # Enrolled via a payment gateway.
    BACKEND = 102  # Enrolled via backend process.
    RESTAPI = 103  # Enrolled via REST API.


class Enrollment(SoftDeletedEntity):
    """Represents a product enrollment, supporting digital products, services, courses, and subscriptions."""

    __collection__ = "enrollments"

    user_id: UniqueId = Field(..., description="Identifier of the enrolled user.")
    country_id: UniqueId = Field(..., description="Country associated with the enrollment.")
    product_type_id: int = Field(..., description="Type of the enrolled product.")
    product_id: UniqueId = Field(..., description="Identifier of the enrolled product.")
    order_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the associated order."
    )
    subscription_id: Optional[UniqueId] = Field(
        default=None,
        description="Identifier of the associated subscription, if applicable.",
    )
    parent_id: Optional[UniqueId] = Field(
        default=None,
        description="Identifier of the parent enrollment, if part of a bundle or series.",
    )
    title: Optional[str] = Field(default=None, description="")
    description: Optional[str] = Field(default=None, description="")
    started_at: datetime = Field(..., description="Start date of the enrollment.")
    expired_at: Optional[datetime] = Field(
        default=None, description="Expiration date of the enrollment, if applicable."
    )
    buffer_expired_at: Optional[datetime] = Field(
        default=None, description="Grace period expiration date, if applicable."
    )
    mode_id: int = Field(
        default=EnrollmentMode.UNKNOWN.value,
        description="Mode of enrollment (e.g., backend, REST API).",
    )
    status_id: int = Field(
        default=EnrollmentStatus.UNKNOWN.value,
        description="Current status of the enrollment (e.g., active, expired).",
    )
    is_free: bool = Field(
        default=False, description="Indicates if the enrollment is free."
    )
    remarks: Optional[List[str]] = Field(
        default=None, description="Additional notes or remarks about the enrollment."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the record was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created the record."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp of the last modification."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified the record."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the enrollment is currently active."
    )

    @property
    def product_type(self) -> ProductType:
        return ProductType(self.product_type_id)

    @product_type.setter
    def product_type(self, _type: ProductType):
        self.product_type_id = _type.value

    @property
    def mode(self) -> EnrollmentMode:
        return EnrollmentMode(self.mode_id)

    @mode.setter
    def mode(self, mode: EnrollmentMode):
        self.mode_id = mode.value

    @property
    def status(self) -> EnrollmentStatus:
        return EnrollmentStatus(self.status_id)

    @status.setter
    def status(self, _status: EnrollmentStatus):
        self.status_id = _status.value

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        USER_ID = "UserId"
        COUNTRY_ID = "CountryId"
        PRODUCT_TYPE_ID = "ProductTypeId"
        PRODUCT_ID = "ProductId"
        ORDER_ID = "OrderId"
        SUBSCRIPTION_ID = "SubscriptionId"
        PARENT_ID = "ParentId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        STARTED_AT = "StartedAt"
        EXPIRED_AT = "ExpiredAt"
        BUFFER_EXPIRED_AT = "BufferExpiredAt"
        MODE_ID = "ModeId"
        STATUS_ID = "StatusId"
        IS_FREE = "IsFree"
        REMARKS = "Remarks"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class EnrollmentNote(SoftDeletedEntity):
    """Represents a note associated with an enrollment, capturing additional information or comments."""

    __collection__ = "enrollmentnotes"

    enrollment_id: UniqueId = Field(
        ..., description="Unique identifier of the associated enrollment."
    )
    enrollment_status_id: int = Field(
        ..., description="Current status of the enrollment when the note was created."
    )
    title: str = Field(
        ..., description="Short title summarizing the content of the note."
    )
    description: Optional[str] = Field(
        default=None,
        description="Detailed information about the note, providing more context.",
    )
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Visibility level of the note (e.g., Draft, Public).",
    )
    remarks: Optional[List[str]] = Field(
        default=None,
        description="Additional information or internal comments about the note.",
    )
    extras: Optional[Dict[str, Any]] = Field(
        default=None, description="Additional data related to the note."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of when the note was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created the note."
    )
    is_active: bool = Field(
        default=True,
        description="Indicates if the note is currently active and visible.",
    )

    @property
    def enrollment_status(self) -> EnrollmentStatus:
        """Get the enrollment status as an enum."""
        return EnrollmentStatus(self.enrollment_status_id)

    @enrollment_status.setter
    def enrollment_status(self, status: EnrollmentStatus) -> None:
        """Set the enrollment status using the enum."""
        self.enrollment_status_id = status.value

    @property
    def visibility(self) -> Visibility:
        """Get the visibility status as an enum."""
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, visibility: Visibility) -> None:
        """Set the visibility status using the enum."""
        self.visibility_id = visibility.value

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        ENROLLMENT_ID = "EnrollmentId"
        ENROLLMENT_STATUS_ID = "EnrollmentStatusId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        REMARKS = "Remarks"
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        IS_ACTIVE = "IsActive"
