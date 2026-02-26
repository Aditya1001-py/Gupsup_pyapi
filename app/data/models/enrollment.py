from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, AuditableEntity
from ...core.base import UniqueId
from ...schemas.enums import Visibility
from .product import ProductType


class EnrollmentStatus(Enum):
    """
    Enum representing different enrollment status codes.

    Attributes:
        ACTIVE (int): Active enrollment with access to premium content (value=101).
        INACTIVE (int): Inactive enrollment due to internal changes like payment pending, trial stuck, webhook stuck (value=102).
        SUSPENDED (int): Enrollment suspended by Admin/Manager (value=103).
        CANCELLED (int): Permanently cancelled enrollment, cannot be restarted (value=104).
        EXPIRED (int): Enrollment expired naturally (value=105).
    """

    ACTIVE = 101
    INACTIVE = 102
    SUSPENDED = 103
    CANCELLED = 104
    EXPIRED = 105


class EnrollmentMode(Enum):
    """
    Enum representing different enrollment modes.

    Attributes:
        UNKNOWN (int): Undefined or unknown mode (value=0).
        GATEWAY (int): Enrolled via a payment gateway (value=101).
        BACKEND (int): Enrolled via backend process (value=102).
        RESTAPI (int): Enrolled via REST API (value=103).
    """

    UNKNOWN = 0
    GATEWAY = 101
    BACKEND = 102
    RESTAPI = 103


class Enrollment(SoftDeletedEntity, AuditableEntity):
    """Model representing a product enrollment with course access, subscription details, and lifecycle management."""

    __collection__ = "enrollments"

    user_id: UniqueId = Field(..., description="Identifier of the enrolled user.")
    country_id: UniqueId = Field(
        ..., description="Country associated with the enrollment."
    )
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
    title: Optional[str] = Field(
        default=None, description="Title or name of the enrollment."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of the enrollment."
    )
    started_at: datetime = Field(..., description="Start date of the enrollment.")
    expired_at: Optional[datetime] = Field(
        default=None, description="Expiration date of the enrollment, if applicable."
    )
    extended_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the enrollment was extended, if applicable.",
    )
    buffer_expired_at: Optional[datetime] = Field(
        default=None, description="Grace period expiration date, if applicable."
    )
    mode_id: int = Field(
        default=EnrollmentMode.UNKNOWN.value,
        description="Mode of enrollment (e.g., backend, REST API).",
    )
    status_id: int = Field(
        default=EnrollmentStatus.INACTIVE.value,
        description="Current status of the enrollment (e.g., active, expired).",
    )
    is_free: bool = Field(
        default=False, description="Indicates if the enrollment is free."
    )
    is_trial: bool = Field(
        default=False, description="Indicates if the enrollment is a trial."
    )
    remarks: Optional[List[str]] = Field(
        default_factory=list,
        description="Additional notes or remarks about the enrollment.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the enrollment is currently active."
    )

    @property
    def product_type(self) -> ProductType:
        """Returns the product type as an enum."""
        return ProductType(self.product_type_id)

    @product_type.setter
    def product_type(self, _type: ProductType):
        self.product_type_id = _type.value

    @property
    def mode(self) -> EnrollmentMode:
        """Returns the enrollment mode as an enum."""
        return EnrollmentMode(self.mode_id)

    @mode.setter
    def mode(self, mode: EnrollmentMode):
        self.mode_id = mode.value

    @property
    def status(self) -> EnrollmentStatus:
        """Returns the enrollment status as an enum."""
        return EnrollmentStatus(self.status_id)

    @status.setter
    def status(self, _status: EnrollmentStatus):
        self.status_id = _status.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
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
        EXTENDED_AT = "ExtendedAt"
        BUFFER_EXPIRED_AT = "BufferExpiredAt"
        MODE_ID = "ModeId"
        STATUS_ID = "StatusId"
        IS_FREE = "IsFree"
        IS_TRIAL = "IsTrial"
        REMARKS = "Remarks"
        IS_ACTIVE = "IsActive"


class EnrollmentEventType(Enum):
    """
    Enum representing different types of enrollment-related events.

    Attributes:
        ENROLLMENT_ACTIVATED (int): Enrollment activated with premium content access (value=101).
        ENROLLMENT_DEACTIVATED (int): Enrollment deactivated due to internal changes (value=102).
        ENROLLMENT_SUSPENDED (int): Enrollment suspended by Admin/Manager (value=103).
        ENROLLMENT_RESUMED (int): Enrollment resumed from suspension (value=104).
        ENROLLMENT_CANCELLED (int): Enrollment permanently cancelled (value=105).
        ENROLLMENT_EXPIRED (int): Enrollment expired naturally (value=106).
        ENROLLMENT_EXTENDED (int): Enrollment period extended (value=107).
        ENROLLMENT_REVERTED (int): Enrollment changes reverted to previous state (value=108).
    """

    # Enrollment Status Change Events (100+)
    ENROLLMENT_ACTIVATED = 101
    ENROLLMENT_DEACTIVATED = 102
    ENROLLMENT_SUSPENDED = 103
    ENROLLMENT_RESUMED = 104
    ENROLLMENT_CANCELLED = 105
    ENROLLMENT_EXPIRED = 106
    ENROLLMENT_EXTENDED = 107
    ENROLLMENT_REVERTED = 108


class EnrollmentEvent(SoftDeletedEntity):
    """Represents an event associated with an enrollment, including its type, description, visibility, and metadata."""

    __collection__ = "enrollmentevents"

    type_id: int = Field(
        ..., description="Type of the event as defined in EnrollmentEventType."
    )
    enrollment_id: UniqueId = Field(
        ..., description="Unique identifier of the associated enrollment."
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
    def type(self) -> EnrollmentEventType:
        """Gets the current event type as an EnrollmentEventType enum."""
        return EnrollmentEventType(self.type_id)

    @type.setter
    def type(self, _type: EnrollmentEventType):
        """Sets the event type using an EnrollmentEventType enum."""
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

        ENROLLMENT_ID = "EnrollmentId"
        TYPE_ID = "TypeId"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        METADATA = "Metadata"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
