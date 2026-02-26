from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import (
    SoftDeletedEntity,
    AuditableEntity,
    BaseExtendedAttribute,
)
from .product import ProductType
from .tax import TaxItem
from ...schemas.enums import Visibility, FeeAppliedType, FeeType, PaymentMethod, TaxType
from ...core.utils import parse_bool
from ...core.base import UniqueId


class SubscriptionStatus(Enum):
    """Defines the status of a subscription.

    Attributes:
        CREATED: Subscription has been created but not yet authenticated
        AUTHENTICATED: Subscription has been authenticated and is ready for activation
        ACTIVE: Subscription is currently active and billing
        PENDING: Subscription is pending activation or payment
        HALTED: Subscription has been temporarily halted
        CANCELLED: Subscription has been cancelled by user or system
        COMPLETED: Subscription has completed all billing cycles
        EXPIRED: Subscription has expired and is no longer valid
        PAUSED: Subscription is temporarily paused
    """

    CREATED = 100
    AUTHENTICATED = 101
    ACTIVE = 102
    PENDING = 103
    HALTED = 104
    CANCELLED = 105
    COMPLETED = 106
    EXPIRED = 107
    PAUSED = 108

    def to_rzp(self) -> str:
        """Convert internal SubscriptionStatus to Razorpay-compatible string."""
        rzp_map = {
            SubscriptionStatus.CREATED: "created",
            SubscriptionStatus.AUTHENTICATED: "authenticated",
            SubscriptionStatus.ACTIVE: "active",
            SubscriptionStatus.PENDING: "pending",
            SubscriptionStatus.HALTED: "halted",
            SubscriptionStatus.CANCELLED: "cancelled",
            SubscriptionStatus.COMPLETED: "completed",
            SubscriptionStatus.EXPIRED: "expired",
            SubscriptionStatus.PAUSED: "paused",
        }
        return rzp_map.get(self, "created")

    @classmethod
    def from_rzp(cls, status: Optional[str] = None) -> "SubscriptionStatus":
        """Convert Razorpay status string to internal SubscriptionStatus enum."""
        mapping = {
            "created": cls.CREATED,
            "authenticated": cls.AUTHENTICATED,
            "active": cls.ACTIVE,
            "pending": cls.PENDING,
            "halted": cls.HALTED,
            "cancelled": cls.CANCELLED,
            "completed": cls.COMPLETED,
            "expired": cls.EXPIRED,
            "paused": cls.PAUSED,
        }
        return mapping.get(status.lower(), cls.CREATED) if status else cls.CREATED


class SubscriptionScheduleChangeType(Enum):
    """Specifies when subscription schedule changes take effect.

    Attributes:
        NOW: Changes take effect immediately
        CYCLE_END: Changes take effect at the end of current billing cycle
    """

    NOW = 100
    CYCLE_END = 101

    def to_rzp(self) -> str:
        """Convert internal change type to Razorpay-compatible string."""
        return {
            SubscriptionScheduleChangeType.NOW: "now",
            SubscriptionScheduleChangeType.CYCLE_END: "cycle_end",
        }.get(self, "")

    @classmethod
    def from_rzp(cls, value: Optional[str] = None) -> "SubscriptionScheduleChangeType":
        """Convert Razorpay string to internal SubscriptionScheduleChangeType enum."""
        mapping = {"now": cls.NOW, "cycle_end": cls.CYCLE_END}
        return mapping.get(value.lower(), cls.NOW) if value else cls.NOW


class SubscriptionManageType(Enum):
    """Defines whether subscription management is handled internally or via a payment gateway.

    Attributes:
        GATEWAY: Subscription is managed by external payment gateway
        INTERNAL: Subscription is managed internally by the system
    """

    GATEWAY = 100
    INTERNAL = 200


class Subscription(SoftDeletedEntity, AuditableEntity):
    """Model representing a subscription."""

    __collection__ = "subscriptions"

    user_id: UniqueId = Field(..., description="Identifier of the subscribed user.")
    country_id: UniqueId = Field(
        ..., description="Country associated with the subscription."
    )
    product_type_id: int = Field(
        ..., description="Type of product for the subscription."
    )
    product_id: UniqueId = Field(
        ..., description="Product identifier for the subscription."
    )
    plan_id: UniqueId = Field(..., description="Plan identifier for the subscription.")
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Pricing details associated with the plan."
    )
    gateway_id: Optional[UniqueId] = Field(
        default=None, description="Payment gateway identifier."
    )
    gateway_subscription_id: Optional[str] = Field(
        default=None, description="External subscription ID from the payment gateway."
    )
    manage_type_id: int = Field(
        default=SubscriptionManageType.GATEWAY.value,
        description="How the subscription is managed.",
    )
    billing_cycle_count: int = Field(
        ..., description="Total billing cycles for the subscription."
    )
    started_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the subscription started."
    )
    plan_quantity: int = Field(
        default=1, description="Quantity of the plan charged (e.g., 1x plan amount)."
    )
    current_started_at: Optional[datetime] = Field(
        default=None, description="Start date of the current billing cycle."
    )
    current_ended_at: Optional[datetime] = Field(
        default=None, description="End date of the current billing cycle."
    )
    ended_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the subscription ended."
    )
    charged_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the subscription was last charged."
    )
    auth_attempts: int = Field(
        default=0, description="Number of authentication attempts."
    )
    has_auth_payment: bool = Field(
        default=False, description="Whether subscription has authorized payment."
    )
    auth_order_id: Optional[UniqueId] = Field(
        default=None, description="Order ID used for authentication attempts."
    )
    validity: int = Field(
        ..., description="Validity period of the subscription in days."
    )
    buffer_validity: Optional[int] = Field(
        default=None, description="Additional buffer validity period in days."
    )
    has_trial: bool = Field(
        default=False,
        description="Indicates whether the subscription includes a trial period.",
    )
    trial_plan_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial plan."
    )
    trial_pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the trial plan pricing."
    )
    trial_validity: Optional[int] = Field(
        default=None, description="Validity of the trial period in days."
    )
    convertion_order_id: Optional[UniqueId] = Field(
        default=None, description="Order ID for converting trial to paid subscription."
    )
    status_id: int = Field(
        default=SubscriptionStatus.CREATED.value,
        description="Current status of the subscription.",
    )
    paid_count: int = Field(
        default=0, description="Number of paid billing cycles completed."
    )
    has_scheduled_changes: bool = Field(
        default=False,
        description="Indicates if there are scheduled changes to the subscription.",
    )
    schedule_change_type_id: Optional[int] = Field(
        default=None, description="Type of scheduled change to the subscription."
    )
    remaining_count: int = Field(
        default=0, description="Number of remaining billing cycles."
    )
    payment_method_id: Optional[int] = Field(
        default=None, description="Identifier for the payment method used."
    )
    payment_method_detail: Optional[str] = Field(
        default=None, description="Additional details about the payment method."
    )
    max_amount_limit: Optional[int] = Field(
        default=None,
        description="The maximum amount that can be debited in a single charge.",
    )
    tax_type_id: int = Field(
        default=TaxType.INCLUDED.value, description="Tax type applied to the product."
    )
    applied_taxes: List[TaxItem] = Field(
        default_factory=list,
        description="List of tax items applied to the subscription",
    )
    fee_type_id: Optional[int] = Field(
        default=None, description="Type of fee applied to the product."
    )
    fee_applied_type_id: Optional[int] = Field(
        default=None, description="How the fee is applied to the product."
    )
    fee_price: Optional[int] = Field(
        default=None,
        description="Service fee associated with the product (in the smallest currency unit).",
    )
    fee_percentage: Optional[float] = Field(
        default=None, description="Percentage-based service fee, if applicable."
    )

    error_detail: Optional[str] = Field(
        default=None,
        description="Details of any errors associated with the subscription.",
    )

    @property
    def product_type(self) -> ProductType:
        return ProductType(self.product_type_id)

    @product_type.setter
    def product_type(self, _type: ProductType):
        self.product_type_id = _type.value

    @property
    def manage_type(self) -> SubscriptionManageType:
        return SubscriptionManageType(self.manage_type_id)

    @manage_type.setter
    def manage_type(self, _type: SubscriptionManageType):
        self.manage_type_id = _type.value

    @property
    def status(self) -> SubscriptionStatus:
        return SubscriptionStatus(self.status_id)

    @status.setter
    def status(self, _status: SubscriptionStatus):
        self.status_id = _status.value

    @property
    def schedule_change_type(self) -> Optional[SubscriptionScheduleChangeType]:
        if self.schedule_change_type_id is not None:
            return SubscriptionScheduleChangeType(self.schedule_change_type_id)
        return None

    @schedule_change_type.setter
    def schedule_change_type(
        self, change_type: Optional[SubscriptionScheduleChangeType] = None
    ):
        if change_type is not None:
            self.schedule_change_type_id = change_type.value
            return
        self.schedule_change_type_id = None

    @property
    def payment_method(self) -> Optional[PaymentMethod]:
        if self.payment_method_id is not None:
            return PaymentMethod(self.payment_method_id)
        return None

    @payment_method.setter
    def payment_method(self, method: Optional[PaymentMethod] = None):
        if method is not None:
            self.payment_method_id = method.value
            return
        self.payment_method_id = None

    @property
    def tax_type(self) -> TaxType:
        return TaxType(self.tax_type_id)

    @tax_type.setter
    def tax_type(self, _type: TaxType):
        self.tax_type_id = _type.value

    @property
    def fee_type(self) -> Optional[FeeType]:
        return FeeType(self.fee_type_id) if self.fee_type_id is not None else None

    @fee_type.setter
    def fee_type(self, _type: Optional[FeeType] = None):
        self.fee_type_id = _type.value if _type is not None else None

    @property
    def fee_applied_type(self) -> Optional[FeeAppliedType]:
        return (
            FeeAppliedType(self.fee_applied_type_id)
            if self.fee_applied_type_id is not None
            else None
        )

    @fee_applied_type.setter
    def fee_applied_type(self, applied_type: Optional[FeeAppliedType] = None):
        self.fee_applied_type_id = (
            applied_type.value if applied_type is not None else None
        )

    def update_with_rzp(self, rzp: Dict[str, Any]) -> None:
        self.status = SubscriptionStatus.from_rzp(rzp.get("status"))

        self.started_at = (
            datetime.fromtimestamp(timestamp=rzp.get("start_at", 0), tz=timezone.utc)
            if rzp.get("start_at")
            else None
        )

        self.current_started_at = (
            datetime.fromtimestamp(
                timestamp=rzp.get("current_start", 0), tz=timezone.utc
            )
            if rzp.get("current_start")
            else None
        )

        self.current_ended_at = (
            datetime.fromtimestamp(timestamp=rzp.get("current_end", 0), tz=timezone.utc)
            if rzp.get("current_end")
            else None
        )

        self.charged_at = (
            datetime.fromtimestamp(timestamp=rzp.get("charge_at", 0), tz=timezone.utc)
            if rzp.get("charge_at")
            else None
        )

        self.ended_at = (
            datetime.fromtimestamp(timestamp=rzp.get("end_at", 0), tz=timezone.utc)
            if rzp.get("end_at")
            else None
        )

        self.paid_count = int(rzp.get("paid_count", self.paid_count))
        self.auth_attempts = int(rzp.get("auth_attempts", 0))
        self.has_scheduled_changes = parse_bool(rzp.get("has_scheduled_changes", False))
        self.schedule_change_type = SubscriptionScheduleChangeType.from_rzp(
            rzp.get("change_scheduled_at")
        )
        self.remaining_count = int(rzp.get("remaining_count", self.remaining_count))
        self.payment_method = PaymentMethod.from_rzp(rzp.get("payment_method"))

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        USER_ID = "UserId"
        COUNTRY_ID = "CountryId"
        PRODUCT_TYPE_ID = "ProductTypeId"
        PRODUCT_ID = "ProductId"
        PLAN_ID = "PlanId"
        PRICING_ID = "PricingId"
        GATEWAY_ID = "GatewayId"
        GATEWAY_SUBSCRIPTION_ID = "GatewaySubscriptionId"
        MANAGE_TYPE_ID = "ManageTypeId"
        BILLING_CYCLE_COUNT = "BillingCycleCount"
        STARTED_AT = "StartedAt"
        PLAN_QUANTITY = "PlanQuantity"
        CURRENT_STARTED_AT = "CurrentStartedAt"
        CURRENT_ENDED_AT = "CurrentEndedAt"
        ENDED_AT = "EndedAt"
        CHARGED_AT = "ChargedAt"
        AUTH_ATTEMPTS = "AuthAttempts"
        HAS_AUTH_PAYMENT = "HasAuthPayment"
        AUTH_ORDER_ID = "AuthOrderId"
        VALIDITY = "Validity"
        BUFFER_VALIDITY = "BufferValidity"
        HAS_TRIAL = "HasTrial"
        TRIAL_PLAN_ID = "TrialPlanId"
        TRIAL_PRICING_ID = "TrialPricingId"
        TRIAL_VALIDITY = "TrialValidity"
        CONVERTION_ORDER_ID = "ConvertionOrderId"
        STATUS_ID = "StatusId"
        PAID_COUNT = "PaidCount"
        HAS_SCHEDULED_CHANGES = "HasScheduledChanges"
        SCHEDULE_CHANGE_TYPE_ID = "ScheduleChangeTypeId"
        REMAINING_COUNT = "RemainingCount"
        PAYMENT_METHOD_ID = "PaymentMethodId"
        PAYMENT_METHOD_DETAIL = "PaymentMethodDetail"
        MAX_AMOUNT_LIMIT = "MaxAmountLimit"
        TAX_TYPE_ID = "TaxTypeId"
        APPLIED_TAXES = "AppliedTaxes"
        FEE_TYPE_ID = "FeeTypeId"
        FEE_APPLIED_TYPE_ID = "FeeAppliedTypeId"
        FEE_PRICE = "FeePrice"
        FEE_PERCENTAGE = "FeePercentage"
        ERROR_DETAIL = "ErrorDetail"


class SubscriptionExtendedAttribute(BaseExtendedAttribute):
    """Model representing extended attributes for a subscription."""

    __collection__ = "subscriptionextendedattributes"

    class Keys:
        RAZORPAY_ADDON_ITEM_ATTRIBUTE_ID = "RazorpayAddonItemAttributeId"
        RAZORPAY_SUBSCRIPTION_PLAN_ATTRIBUTE_ID = "RazorpaySubscriptionPlanAttributeId"
        RAZORPAY_SUBSCRIPTION_AUTH_PAYMENT_ID = "RazorpaySubscriptionAuthPaymentId"


class SubscriptionEventType(Enum):
    """
    Enum representing different types of subscription-related events.

    Attributes:
        SUBSCRIPTION_CREATED (int): Subscription created in the system (value=100).
        SUBSCRIPTION_ACTIVATED (int): Subscription activated and billing started (value=101).
        SUBSCRIPTION_AUTHENTICATED (int): Subscription authenticated with payment method (value=102).
        SUBSCRIPTION_CHARGED (int): Successful billing charge processed (value=103).
        SUBSCRIPTION_CHARGE_FAILED (int): Billing charge attempt failed (value=104).
        SUBSCRIPTION_PAUSED (int): Subscription temporarily paused (value=105).
        SUBSCRIPTION_RESUMED (int): Subscription resumed from paused state (value=106).
        SUBSCRIPTION_CANCELLED (int): Subscription cancelled by user or system (value=107).
        SUBSCRIPTION_EXPIRED (int): Subscription expired and billing stopped (value=108).
        SUBSCRIPTION_COMPLETED (int): Subscription completed all billing cycles (value=109).
        SUBSCRIPTION_HALTED (int): Subscription halted due to payment issues (value=110).
        SUBSCRIPTION_UPDATED (int): Subscription plan or details updated (value=111).
        TRIAL_STARTED (int): Trial period started for subscription (value=200).
        TRIAL_ENDED (int): Trial period ended for subscription (value=201).
        TRIAL_CONVERTED (int): Trial converted to paid subscription (value=202).
        PAYMENT_METHOD_UPDATED (int): Payment method changed for subscription (value=300).
        PAYMENT_METHOD_FAILED (int): Payment method validation failed (value=301).
        PLAN_CHANGED (int): Subscription plan upgraded or downgraded (value=400).
        PLAN_SCHEDULED (int): Plan change scheduled for future billing cycle (value=401).
        INVOICE_GENERATED (int): Invoice generated for billing cycle (value=500).
        INVOICE_PAID (int): Invoice successfully paid (value=501).
        INVOICE_FAILED (int): Invoice payment failed (value=502).
    """

    # Subscription Lifecycle Events (100+)
    SUBSCRIPTION_CREATED = 100
    SUBSCRIPTION_ACTIVATED = 101
    SUBSCRIPTION_AUTHENTICATED = 102
    SUBSCRIPTION_CHARGED = 103
    SUBSCRIPTION_CHARGE_FAILED = 104
    SUBSCRIPTION_PAUSED = 105
    SUBSCRIPTION_RESUMED = 106
    SUBSCRIPTION_CANCELLED = 107
    SUBSCRIPTION_EXPIRED = 108
    SUBSCRIPTION_COMPLETED = 109
    SUBSCRIPTION_HALTED = 110
    SUBSCRIPTION_UPDATED = 111

    # Trial Events (200+)
    TRIAL_STARTED = 200
    TRIAL_ENDED = 201
    TRIAL_CONVERTED = 202

    # Payment Method Events (300+)
    PAYMENT_METHOD_UPDATED = 300
    PAYMENT_METHOD_FAILED = 301

    # Plan Events (400+)
    PLAN_CHANGED = 400
    PLAN_SCHEDULED = 401

    # Billing Events (500+)
    INVOICE_GENERATED = 500
    INVOICE_PAID = 501
    INVOICE_FAILED = 502


class SubscriptionEvent(SoftDeletedEntity):
    """Represents an event associated with a subscription, including its type, description, visibility, and metadata."""

    __collection__ = "subscriptionevents"

    type_id: int = Field(
        ..., description="Type of the event as defined in SubscriptionEventType."
    )
    subscription_id: UniqueId = Field(
        ..., description="Unique identifier of the associated subscription."
    )
    description: Optional[str] = Field(
        default=None, description="Short description or message describing the event."
    )
    visibility_id: int = Field(
        default=Visibility.PUBLIC.value,
        description="Visibility of the event (e.g., Internal, Public).",
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default=None,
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
    def type(self) -> SubscriptionEventType:
        """Gets the current event type as a SubscriptionEventType enum."""
        return SubscriptionEventType(self.type_id)

    @type.setter
    def type(self, _type: SubscriptionEventType):
        """Sets the event type using a SubscriptionEventType enum."""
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

        SUBSCRIPTION_ID = "SubscriptionId"
        TYPE_ID = "TypeId"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        METADATA = "Metadata"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
