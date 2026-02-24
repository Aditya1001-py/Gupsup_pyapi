from enum import Enum
from pydantic import Field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from .base import EntityBaseModel, SoftDeletedEntity
from ...schemas.enums import Visibility
from ...schemas.enums import ModeOfPayment, TaxType, FeeAppliedType, FeeType
from .product import ProductType
from .tax import TaxItem
from ...core.base import UniqueId


class OrderStatus(Enum):
    """Represents different statuses of an order."""

    CREATED = 100  # Order is created but no payment action has been initiated
    PENDING = 101  # Payment is initiated but not completed
    FAILED = 102  # Payment or order processing failed
    REFUNDED = 103  # Order was refunded after failure or cancellation
    PROCESSING = 104  # Order is being processed (e.g., payment confirmed, in workflow)
    REPLACED = 105  # Order was replaced with a new one (e.g., due to product issue)
    SUCCESS = 250  # Order was successfully completed


class OrderReferral(EntityBaseModel):
    """Represents an order referral with related properties and percentages."""

    id: UniqueId = Field(..., description="Unique identifier for the referral order.")
    code: str = Field(..., description="Referral code associated with the order.")
    user_id: str = Field(..., description="User who referred the order.")
    total_percentage: float = Field(
        ..., ge=0, le=100, description="Total percentage for referral benefits."
    )
    discount_percentage: float = Field(
        ..., ge=0, le=100, description="Discount percentage from the referral."
    )

    class Fields:
        """Field constants for reference and database mapping."""

        ID = "Id"
        CODE = "Code"
        USER_ID = "UserId"
        TOTAL_PERCENTAGE = "TotalPercentage"
        DISCOUNT_PERCENTAGE = "DiscountPercentage"


class Order(SoftDeletedEntity):
    """Represents an order with its details and associated metadata."""

    __collection__ = "orders"

    user_id: UniqueId = Field(..., description="Identifier of the user placing the order.")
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
    is_recurring: Optional[bool] = Field(
        default=None, description="Indicates whether this order is a recurring payment."
    )
    remarks: Optional[str] = Field(
        default=None, description="Additional remarks about the order."
    )
    closed_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the order was closed."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the order was created.",
    )
    created_by: str = Field(..., description="User who created the order.")
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the order was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User who last modified the order."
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

    class Fields(SoftDeletedEntity.Fields):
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
        IS_RECURRING = "IsRecurring"
        REMARKS = "Remarks"
        CLOSED_AT = "ClosedAt"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class OrderCoupon(SoftDeletedEntity):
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
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the coupon was created.",
    )
    is_active: bool = Field(
        default=True, description="Indicates whether the coupon is active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        COUPON_ID = "CouponId"
        PROMO_CODE = "PromoCode"
        DISCOUNT_AMOUNT = "DiscountAmount"
        DISCOUNT_PERCENTAGE = "DiscountPercentage"
        MAX_DISCOUNT_AMOUNT = "MaxDiscountAmount"
        MIN_ORDER_VALUE = "MinOrderValue"
        USES_COUNT = "UsesCount"
        USES_LIMIT = "UsesLimit"
        CREATED_AT = "CreatedAt"
        IS_ACTIVE = "IsActive"


class OrderItemStatus(Enum):
    """Represents the various statuses of an order product."""

    CREATED = 100  # Order created, no payment initiated
    PENDING = 101  # Payment initiated, not yet completed
    FAILED = 102  # Payment or order processing failed
    REFUNDED = 103  # Order refunded after failure or cancellation
    PROCESSING = 104  # Order is being processed (e.g., payment confirmed)
    REPLACED = 105  # Order replaced due to product issue
    SUCCESS = 250  # Order completed successfully


class OrderItem(SoftDeletedEntity):
    """Represents a product associated with an order, including pricing, tax, and promotional details."""

    __collection__ = "orderitems"

    order_id: UniqueId = Field(..., description="Unique identifier of the associated order.")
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
    product_url: Optional[str] = Field(
        default=None, description="URL for the product landing page."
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
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the order was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User who last modified the order."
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

    class Fields(SoftDeletedEntity.Fields):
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
        PRODUCT_URL = "ProductUrl"
        ACTUAL_AMOUNT = "ActualAmount"
        PAID_AMOUNT = "PaidAmount"
        DISCOUNT_AMOUNT = "DiscountAmount"
        IS_PROMO_APPLIED = "IsPromoApplied"
        PROMO_DISCOUNT_AMOUNT = "PromoDiscountAmount"
        TAX_TYPE_ID = "TaxTypeId"
        TAX_AMOUNT = "TaxAmount"
        TAX_PERCENTAGE = "TaxPercentage"
        TAX_HSN_CODE = "TaxHsnCode"
        FEE_TYPE_ID = "FeeTypeId"
        FEE_APPLIED_TYPE_ID = "FeeAppliedTypeId"
        FEE_AMOUNT = "FeeAmount"
        FEE_PERCENTAGE = "FeePercentage"
        REFUND_AMOUNT = "RefundAmount"
        STATUS_ID = "StatusId"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        CLOSED_AT = "ClosedAt"


class OrderNote(SoftDeletedEntity):
    """Represents a note associated with an order, including its status, visibility, and metadata."""

    __collection__ = "ordernotes"

    order_id: UniqueId = Field(..., description="Unique identifier of the associated order.")
    order_item_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique identifier of the associated order item, if any.",
    )
    order_status_id: int = Field(
        ..., description="Status ID of the order when the note was created."
    )
    title: str = Field(..., description="Title of the order note.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the order note."
    )
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Visibility ID of the note (e.g., Draft, Public).",
    )
    comments: Optional[List[str]] = Field(
        default_factory=list, description="Remarks about the order note."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional metadata or context for the order note.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the order note was created.",
    )
    created_by: UniqueId = Field(
        ..., description="Identifier of the user who created the note."
    )
    is_active: bool = Field(default=True, description="Whether the note is active.")

    @property
    def order_status(self) -> OrderStatus:
        """Gets the current order status as an OrderStatus enum."""
        return OrderStatus(self.order_status_id)

    @order_status.setter
    def order_status(self, _status: OrderStatus):
        """Sets the order status using an OrderStatus enum."""
        self.order_status_id = _status.value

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
        ORDER_ITEM_ID = "OrderItemId"
        ORDER_STATUS_ID = "OrderStatusId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        COMMENTS = "Comments"
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        IS_ACTIVE = "IsActive"
