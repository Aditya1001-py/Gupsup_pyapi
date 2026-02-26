from enum import Enum
from pydantic import Field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .base import (
    SoftDeletedEntity,
    AuditableEntity,
    EntityBaseModel,
    BaseExtendedAttribute,
)
from .product import ProductType
from .tax import TaxItem
from ...core.base import UniqueId
from ...schemas.enums import Visibility, ModeOfPayment, TaxType, FeeAppliedType, FeeType


class OrderStatus(Enum):
    """
    Enum representing different statuses of an order.

    Attributes:
        CREATED (int): Order is created but no payment action has been initiated (value=100).
        PENDING (int): Payment is initiated but not completed (value=101).
        FAILED (int): Payment or order processing failed (value=102).
        REFUNDED (int): Order was refunded after failure or cancellation (value=103).
        PROCESSING (int): Order is being processed (e.g., payment confirmed, in workflow) (value=104).
        REPLACED (int): Order was replaced with a new one (e.g., due to product issue) (value=105).
        SUCCESS (int): Order was successfully completed (value=250).
    """

    CREATED = 100
    PENDING = 101
    FAILED = 102
    REFUNDED = 103
    PROCESSING = 104
    REPLACED = 105
    SUCCESS = 250


class OrderReferral(EntityBaseModel):
    """Represents an order referral with related properties and percentages."""

    id: UniqueId = Field(..., description="Unique identifier for the referral order.")
    code: str = Field(..., description="Referral code associated with the order.")
    user_id: UniqueId = Field(..., description="User who referred the order.")
    total_percentage: float = Field(
        ..., ge=0, le=100, description="Total percentage for referral benefits."
    )
    discount_percentage: float = Field(
        ..., ge=0, le=100, description="Discount percentage from the referral."
    )

    class F:
        """Field constants for reference and database mapping."""

        ID = "Id"
        CODE = "Code"
        USER_ID = "UserId"
        TOTAL_PERCENTAGE = "TotalPercentage"
        DISCOUNT_PERCENTAGE = "DiscountPercentage"


class Order(SoftDeletedEntity, AuditableEntity):
    """Represents an order with its details and associated metadata."""

    __collection__ = "orders"

    user_id: UniqueId = Field(
        ..., description="Identifier of the user placing the order."
    )
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Parent order identifier, if any."
    )
    country_id: UniqueId = Field(
        ..., description="Country associated with the subscription."
    )
    subscription_id: Optional[UniqueId] = Field(
        default=None, description="Subscription associated with the order."
    )
    currency: str = Field(
        default="INR", description="Currency in which the order is placed."
    )
    actual_amount: int = Field(
        default=0,
        description="Original amount of the order (in smallest currency unit).",
    )
    paid_amount: int = Field(
        default=0, description="Amount paid for the order (in smallest currency unit)."
    )
    discount_amount: int = Field(
        default=0,
        description="Total discount applied to the order (in smallest currency unit).",
    )
    promo_discount_amount: int = Field(
        default=0,
        description="Discount from promotional offers (in smallest currency unit).",
    )
    tax_amount: int = Field(
        default=0,
        description="Tax amount applied to the order (in smallest currency unit).",
    )
    applied_taxes: List[TaxItem] = Field(
        default_factory=list,
        description="List of tax items applied to the subscription",
    )
    fee_amount: int = Field(
        default=0,
        description="Service fees associated with the order (in smallest currency unit).",
    )
    refund_amount: int = Field(
        default=0, description="Total refunded amount (in smallest currency unit)."
    )
    transfer_amount: int = Field(
        default=0,
        description="Amount to be transferred post deductions (in smallest currency unit).",
    )
    transfer_ids: List[UniqueId] = Field(
        default_factory=list, description="List of transfer identifiers associated."
    )
    mode_of_payment_id: int = Field(
        default=ModeOfPayment.UNKNOWN.value, description="Mode of payment used."
    )
    referral_id: Optional[UniqueId] = Field(
        default=None, description="Referral ID used for the order."
    )
    referral_detail: Optional[OrderReferral] = Field(
        default=None, description="Detailed information about the referral."
    )
    status_id: int = Field(
        default=OrderStatus.CREATED.value, description="Current status of the order."
    )
    gateway_id: Optional[UniqueId] = Field(
        default=None, description="Payment gateway identifier."
    )
    gateway_order_id: Optional[str] = Field(
        default=None, description="Order ID from the payment gateway."
    )
    gateway_fee_amount: Optional[int] = Field(
        default=None,
        description="Fees charged by the payment gateway (in smallest currency unit).",
    )
    gateway_tax_amount: Optional[int] = Field(
        default=None,
        description="Taxes applied by the payment gateway (in smallest currency unit).",
    )
    is_paid: bool = Field(
        default=False, description="Indicates if the order is fully paid."
    )
    paid_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the order is paid."
    )
    is_trial: bool = Field(
        default=False,
        description="Indicates whether this order is created against trial amount.",
    )
    is_recurring: Optional[bool] = Field(
        default=None, description="Indicates whether this order is a recurring payment."
    )
    recurring_cycle_number: Optional[int] = Field(
        default=None,
        description="The cycle number for recurring payments (1st, 2nd, 3rd payment).",
    )
    remarks: Optional[List[str]] = Field(
        default_factory=list, description="List of additional remarks about the order."
    )
    closed_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the order was closed."
    )

    @property
    def mode_of_payment(self) -> ModeOfPayment:
        """Returns the mode of payment as an enum."""
        return ModeOfPayment(self.mode_of_payment_id)

    @mode_of_payment.setter
    def mode_of_payment(self, mode: ModeOfPayment):
        self.mode_of_payment_id = mode.value

    @property
    def status(self) -> OrderStatus:
        """Returns the order status as an enum."""
        return OrderStatus(self.status_id)

    @status.setter
    def status(self, _status: OrderStatus):
        self.status_id = _status.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for reference and database mapping."""

        USER_ID = "UserId"
        PARENT_ID = "ParentId"
        COUNTRY_ID = "CountryId"
        SUBSCRIPTION_ID = "SubscriptionId"
        CURRENCY = "Currency"
        ACTUAL_AMOUNT = "ActualAmount"
        PAID_AMOUNT = "PaidAmount"
        DISCOUNT_AMOUNT = "DiscountAmount"
        PROMO_DISCOUNT_AMOUNT = "PromoDiscountAmount"
        TAX_AMOUNT = "TaxAmount"
        APPLIED_TAXES = "AppliedTaxes"
        FEE_AMOUNT = "FeeAmount"
        REFUND_AMOUNT = "RefundAmount"
        TRANSFER_AMOUNT = "TransferAmount"
        TRANSFER_IDS = "TransferIds"
        MODE_OF_PAYMENT_ID = "ModeOfPaymentId"
        REFERRAL_ID = "ReferralId"
        REFERRAL_DETAIL = "ReferralDetail"
        STATUS_ID = "StatusId"
        GATEWAY_ID = "GatewayId"
        GATEWAY_ORDER_ID = "GatewayOrderId"
        GATEWAY_FEE_AMOUNT = "GatewayFeeAmount"
        GATEWAY_TAX_AMOUNT = "GatewayTaxAmount"
        IS_PAID = "IsPaid"
        PAID_AT = "PaidAt"
        IS_TRIAL = "IsTrial"
        IS_RECURRING = "IsRecurring"
        RECURRING_CYCLE_NUMBER = "RecurringCycleNumber"
        REMARKS = "Remarks"
        CLOSED_AT = "ClosedAt"


class OrderCoupon(SoftDeletedEntity, AuditableEntity):
    """Represents a coupon applied to an order with details of discounts and usage limits."""

    __collection__ = "ordercoupons"

    coupon_id: UniqueId = Field(..., description="Unique identifier of the coupon.")
    promo_code: str = Field(
        ..., description="Promotional code associated with the coupon."
    )
    discount_amount: Optional[int] = Field(
        default=None, description="Discount amount applied (in smallest currency unit)."
    )
    discount_percentage: Optional[float] = Field(
        default=None, description="Percentage discount applied."
    )
    max_discount_amount: Optional[int] = Field(
        default=None, description="Maximum discount allowed for this coupon."
    )
    min_order_value: Optional[int] = Field(
        default=None, description="Minimum order value required to apply the coupon."
    )
    uses_count: int = Field(
        default=0, description="Number of times the coupon has been used."
    )
    uses_limit: int = Field(
        default=0, description="Maximum allowed uses for the coupon."
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the coupon is active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        COUPON_ID = "CouponId"
        PROMO_CODE = "PromoCode"
        DISCOUNT_AMOUNT = "DiscountAmount"
        DISCOUNT_PERCENTAGE = "DiscountPercentage"
        MAX_DISCOUNT_AMOUNT = "MaxDiscountAmount"
        MIN_ORDER_VALUE = "MinOrderValue"
        USES_COUNT = "UsesCount"
        USES_LIMIT = "UsesLimit"
        IS_ACTIVE = "IsActive"


class OrderItemStatus(Enum):
    """
    Enum representing the various statuses of an order item.

    Attributes:
        CREATED (int): Order created, no payment initiated (value=100).
        PENDING (int): Payment initiated, not yet completed (value=101).
        FAILED (int): Payment or order processing failed (value=102).
        REFUNDED (int): Order refunded after failure or cancellation (value=103).
        PROCESSING (int): Order is being processed (e.g., payment confirmed) (value=104).
        REPLACED (int): Order replaced due to product issue (value=105).
        SUCCESS (int): Order completed successfully (value=250).
    """

    CREATED = 100
    PENDING = 101
    FAILED = 102
    REFUNDED = 103
    PROCESSING = 104
    REPLACED = 105
    SUCCESS = 250


class OrderItem(SoftDeletedEntity, AuditableEntity):
    """Represents a product associated with an order, including pricing, tax, and promotional details."""

    __collection__ = "orderitems"

    order_id: UniqueId = Field(
        ..., description="Unique identifier of the associated order."
    )
    product_id: UniqueId = Field(..., description="Unique identifier of the product.")
    product_type_id: int = Field(
        default=ProductType.UNKNOWN.value,
        description="Type of the product (e.g., subscription, one-time).",
    )
    parent_product_id: Optional[UniqueId] = Field(
        default=None,
        description="Identifier of the parent product, if part of a bundle.",
    )
    plan_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the associated plan, if applicable."
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the associated pricing, if applicable."
    )
    is_attached_product: bool = Field(
        default=False, description="Indicates if this is an add-on or attached product."
    )
    sku: Optional[str] = Field(
        default=None,
        description="Stock Keeping Unit identifier for inventory management.",
    )
    title: str = Field(..., description="Name of the product.")
    description: Optional[str] = Field(
        default=None, description="Brief product description."
    )
    quantity: int = Field(
        default=1, description="Quantity of the product in the order."
    )
    actual_amount: int = Field(
        default=0, description="Base price of the product (in smallest currency unit)."
    )
    paid_amount: int = Field(
        default=0,
        description="Amount paid for the product (in smallest currency unit).",
    )
    discount_amount: int = Field(
        default=0, description="Total discount applied (in smallest currency unit)."
    )
    is_promo_applied: bool = Field(
        default=False, description="Whether a promotional discount is applied."
    )
    promo_discount_amount: int = Field(
        default=0,
        description="Discount from promotional offer (in smallest currency unit).",
    )
    tax_amount: int = Field(
        default=0, description="Total tax amount (in smallest currency unit)."
    )
    tax_type_id: int = Field(
        default=TaxType.INCLUDED.value,
        description="Type of tax applied to the product.",
    )
    applied_tax_ids: List[UniqueId] = Field(
        default_factory=list,
        description="List of tax item IDs applied to the order item",
    )
    tax_hsn_code: Optional[str] = Field(
        default=None,
        description="HSN (Harmonized System Nomenclature) code for tax classification.",
    )
    fee_amount: int = Field(
        default=0, description="Total service fee (in smallest currency unit)."
    )
    fee_type_id: Optional[int] = Field(
        default=None, description="Type of additional fee, if applicable."
    )
    fee_applied_type_id: Optional[int] = Field(
        default=None, description="Method of applying the fee, if applicable."
    )
    fee_percentage: Optional[float] = Field(
        default=None, description="Service fee as a percentage, if applicable."
    )
    refund_amount: int = Field(
        default=0, description="Total refunded amount (in smallest currency unit)."
    )
    status_id: int = Field(
        default=OrderItemStatus.CREATED.value,
        description="Current status of the order product.",
    )

    @property
    def product_type(self) -> ProductType:
        """Returns the product type as an enum."""
        return ProductType(self.product_type_id)

    @product_type.setter
    def product_type(self, _type: ProductType):
        self.product_type_id = _type.value

    @property
    def tax_type(self) -> TaxType:
        """Returns the tax type as an enum."""
        return TaxType(self.tax_type_id)

    @tax_type.setter
    def tax_type(self, _type: TaxType):
        self.tax_type_id = _type.value

    @property
    def fee_type(self) -> Optional[FeeType]:
        """Returns the fee type as an enum if set."""
        return FeeType(self.fee_type_id) if self.fee_type_id is not None else None

    @fee_type.setter
    def fee_type(self, _type: Optional[FeeType] = None):
        self.fee_type_id = _type.value if _type is not None else None

    @property
    def fee_applied_type(self) -> Optional[FeeAppliedType]:
        """Returns the fee applied type as an enum if set."""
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

    @property
    def status(self) -> OrderItemStatus:
        """Returns the product type as an enum."""
        return OrderItemStatus(self.status_id)

    @status.setter
    def status(self, _status: OrderItemStatus):
        self.status_id = _status.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        ORDER_ID = "OrderId"
        PRODUCT_ID = "ProductId"
        PRODUCT_TYPE_ID = "ProductTypeId"
        PARENT_PRODUCT_ID = "ParentProductId"
        PLAN_ID = "PlanId"
        PRICING_ID = "PricingId"
        IS_ATTACHED_PRODUCT = "IsAttachedProduct"
        SKU = "Sku"
        TITLE = "Title"
        DESCRIPTION = "Description"
        QUANTITY = "Quantity"
        ACTUAL_AMOUNT = "ActualAmount"
        PAID_AMOUNT = "PaidAmount"
        DISCOUNT_AMOUNT = "DiscountAmount"
        IS_PROMO_APPLIED = "IsPromoApplied"
        PROMO_DISCOUNT_AMOUNT = "PromoDiscountAmount"
        TAX_TYPE_ID = "TaxTypeId"
        TAX_AMOUNT = "TaxAmount"
        APPLIED_TAX_IDS = "AppliedTaxIds"
        TAX_HSN_CODE = "TaxHsnCode"
        FEE_TYPE_ID = "FeeTypeId"
        FEE_APPLIED_TYPE_ID = "FeeAppliedTypeId"
        FEE_AMOUNT = "FeeAmount"
        FEE_PERCENTAGE = "FeePercentage"
        REFUND_AMOUNT = "RefundAmount"
        STATUS_ID = "StatusId"


class OrderEventType(Enum):
    """
    Enum representing different types of order-related events.

    Attributes:
        ORDER_CREATED (int): Order created in the system (value=100).
        ORDER_UPDATED (int): Order metadata updated (e.g., billing/shipping info) (value=101).
        ORDER_PENDING (int): Payment initiated and pending (value=102).
        ORDER_PAID (int): Payment successfully received (value=103).
        ORDER_PROCESSING (int): Order fulfillment/processing started (value=104).
        ORDER_COMPLETED (int): Order successfully fulfilled/completed (value=105).
        ORDER_FAILED (int): Payment or processing failed (value=106).
        ORDER_REFUNDED (int): Order fully or partially refunded (value=107).
        ORDER_REPLACED (int): Order replaced with a new one (value=108).
        ORDER_CANCELLED (int): Order cancelled before completion (value=109).
        PRODUCT_PROCESSING (int): Individual product processing started (value=200).
        PRODUCT_COMPLETED (int): Product successfully fulfilled (value=201).
        PRODUCT_FAILED (int): Product processing failed (value=202).
        PRODUCT_REFUNDED (int): Product refunded (value=203).
        PRODUCT_REPLACED (int): Product replaced with another (value=204).
        INVOICE_GENERATED (int): Invoice generated for the order (value=300).
        INVOICE_SENT (int): Invoice sent to customer (value=301).
    """

    # Order-Level Events (100+)
    ORDER_CREATED = 100
    ORDER_UPDATED = 101
    ORDER_PENDING = 102
    ORDER_PAID = 103
    ORDER_PROCESSING = 104
    ORDER_COMPLETED = 105
    ORDER_FAILED = 106
    ORDER_REFUNDED = 107
    ORDER_REPLACED = 108
    ORDER_CANCELLED = 109

    # Product-Level Events (200+)
    PRODUCT_PROCESSING = 200
    PRODUCT_COMPLETED = 201
    PRODUCT_FAILED = 202
    PRODUCT_REFUNDED = 203
    PRODUCT_REPLACED = 204

    # Invoice-Level Events (300+)
    INVOICE_GENERATED = 300
    INVOICE_SENT = 301


class OrderEvent(SoftDeletedEntity):
    """Represents an event associated with an order, including its type, description, visibility, and metadata."""

    __collection__ = "orderevents"

    type_id: int = Field(
        ..., description="Type of the event as defined in OrderEventType."
    )
    order_id: UniqueId = Field(
        ..., description="Unique identifier of the associated order."
    )
    order_item_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique identifier of the associated order item, if any.",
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
    def type(self) -> OrderEventType:
        """Gets the current event type as an OrderEventType enum."""
        return OrderEventType(self.type_id)

    @type.setter
    def type(self, _type: OrderEventType):
        """Sets the event type using an OrderEventType enum."""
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

        ORDER_ID = "OrderId"
        ORDER_ITEM_ID = "OrderItemId"
        TYPE_ID = "TypeId"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        METADATA = "Metadata"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"


class OrderExtendedAttribute(BaseExtendedAttribute):
    """Model representing extended attributes for an order."""

    __collection__ = "orderextendedattributes"

    class Keys:
        """Predefined keys for order extended attributes."""

        pass
