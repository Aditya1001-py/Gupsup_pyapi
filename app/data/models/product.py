from enum import Enum
from typing import List, Optional
from pydantic import Field
from datetime import datetime
from .base import (
    SoftDeletedEntity,
    BaseExtendedAttribute,
    AuditableEntity,
    EntityBaseModel,
)
from ...schemas.enums import (
    Visibility,
    FeeType,
    FeeAppliedType,
    TaxType,
    PaymentMethod,
    UnitPriceType,
    BillingPeriod,
)
from ...core.base import UniqueId


class ProductType(Enum):
    """
    Enum representing different types of products.

    Attributes:
        UNKNOWN (int): Unknown or unspecified product type (value=0).
        SUBSCRIPTION (int): Subscription-based product type (value=100).
        DIGITAL_COINS (int): Digital coins product type (value=200).
    """

    UNKNOWN = 0
    SUBSCRIPTION = 100
    DIGITAL_COINS = 200


class Product(SoftDeletedEntity, AuditableEntity):
    """Model representing a product with various properties, including pricing, dimensions, and tax details."""

    __collection__ = "products"

    type_id: int = Field(
        default=ProductType.UNKNOWN.value, description="Identifier of the product type."
    )
    country_ids: List[UniqueId] = Field(
        default_factory=list,
        description="List of country IDs where the product is available.",
    )
    title: str = Field(..., description="Name or title of the product.")
    sku: str = Field(
        ..., description="Unique stock keeping unit (SKU) for inventory tracking."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of the product."
    )
    external_id: Optional[str] = Field(
        default=None, description="External identifier for integrations or tracking."
    )
    content: Optional[str] = Field(
        default=None, description="Additional content or notes about the product."
    )
    marked_price: int = Field(
        ..., description="Original listed price (in the smallest currency unit)."
    )
    sale_price: Optional[int] = Field(
        default=None,
        description="Discounted or selling price (in the smallest currency unit).",
    )
    fee_type_id: Optional[int] = Field(
        default=None, description="Identifier for the fee type applied."
    )
    fee_applied_type_id: Optional[int] = Field(
        default=None,
        description="Specifies how the fee is applied (e.g., per item, per order).",
    )
    fee_price: Optional[int] = Field(
        default=None,
        description="Fixed service fee amount (in the smallest currency unit).",
    )
    fee_percentage: Optional[float] = Field(
        default=None, description="Percentage-based service fee, if applicable."
    )
    length: Optional[int] = Field(
        default=None, description="Product length in centimeters."
    )
    breadth: Optional[int] = Field(
        default=None, description="Product breadth in centimeters."
    )
    height: Optional[int] = Field(
        default=None, description="Product height in centimeters."
    )
    weight: Optional[int] = Field(default=None, description="Product weight in grams.")
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Visibility status identifier (e.g., draft, live).",
    )
    is_new: bool = Field(default=False, description="Marks the product as newly added.")
    is_digital: bool = Field(
        default=False, description="Indicates if the product is a digital product."
    )
    is_downloadable: Optional[bool] = Field(
        default=None, description="Indicates if the digital product is downloadable."
    )
    is_deliverable: bool = Field(
        default=False,
        description="Indicates if the product can be physically delivered.",
    )
    digital_coins: Optional[int] = Field(
        default=None, description="Digital coins associated with this product."
    )
    download_id: Optional[UniqueId] = Field(
        default=None,
        description="Reference to downloadable asset for digital products.",
    )
    download_preview_id: Optional[UniqueId] = Field(
        default=None,
        description="Reference to preview asset for downloadable products.",
    )
    allow_offers: bool = Field(
        default=True,
        description="Indicates whether offers or discounts can be applied.",
    )
    allow_referrals: bool = Field(
        default=True, description="Indicates whether referral benefits can be applied."
    )
    is_published: bool = Field(
        default=False,
        description="Indicates if the product is published and available for users.",
    )
    published_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when the product was published."
    )
    published_by: Optional[UniqueId] = Field(
        default=None, description="User ID who published the product."
    )
    sorting_order: int = Field(
        default=0, description="Manual sorting order for display in listings."
    )
    tax_type_id: int = Field(
        default=TaxType.INCLUDED.value,
        description="Tax type identifier (e.g., included, excluded).",
    )
    payment_started_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when payment started."
    )
    payment_closed_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when payment was completed."
    )
    hsn_code: Optional[str] = Field(
        default=None, description="HSN code used for GST and taxation purposes."
    )
    unit_price_type_id: Optional[int] = Field(
        default=None, description="Identifier for the unit price calculation type."
    )
    unit_price_value: Optional[float] = Field(
        default=None, description="Value used in unit price calculations."
    )
    validity_days: Optional[int] = Field(
        default=None, description="Validity duration in days from purchase/activation."
    )

    @property
    def product_type(self) -> ProductType:
        return ProductType(self.type_id)

    @product_type.setter
    def product_type(self, _type: ProductType):
        self.type_id = _type.value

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

    @property
    def visibility(self) -> Visibility:
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, _visibility: Visibility):
        self.visibility_id = _visibility.value

    @property
    def tax_type(self) -> TaxType:
        return TaxType(self.tax_type_id)

    @tax_type.setter
    def tax_type(self, _type: TaxType):
        self.tax_type_id = _type.value

    @property
    def unit_price_type(self) -> Optional[UnitPriceType]:
        return (
            UnitPriceType(self.unit_price_type_id)
            if self.unit_price_type_id is not None
            else None
        )

    @unit_price_type.setter
    def unit_price_type(self, price_type: Optional[UnitPriceType] = None):
        self.unit_price_type_id = price_type.value if price_type is not None else None

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        TYPE_ID = "TypeId"
        COUNTRY_IDS = "CountryIds"
        TITLE = "Title"
        SKU = "Sku"
        DESCRIPTION = "Description"
        EXTERNAL_ID = "ExternalId"
        CONTENT = "Content"
        MARKED_PRICE = "MarkedPrice"
        SALE_PRICE = "SalePrice"
        FEE_TYPE_ID = "FeeTypeId"
        FEE_APPLIED_TYPE_ID = "FeeAppliedTypeId"
        FEE_PRICE = "FeePrice"
        FEE_PERCENTAGE = "FeePercentage"
        LENGTH = "Length"
        BREADTH = "Breadth"
        HEIGHT = "Height"
        WEIGHT = "Weight"
        VISIBILITY_ID = "VisibilityId"
        IS_NEW = "IsNew"
        IS_DIGITAL = "IsDigital"
        IS_DOWNLOADABLE = "IsDownloadable"
        IS_DELIVERABLE = "IsDeliverable"
        DIGITAL_COINS = "DigitalCoins"
        DOWNLOAD_ID = "DownloadId"
        DOWNLOAD_PREVIEW_ID = "DownloadPreviewId"
        ALLOW_OFFERS = "AllowOffers"
        ALLOW_REFERRALS = "AllowReferrals"
        IS_PUBLISHED = "IsPublished"
        PUBLISHED_AT = "PublishedAt"
        PUBLISHED_BY = "PublishedBy"
        SORTING_ORDER = "SortingOrder"
        TAX_TYPE_ID = "TaxTypeId"
        PAYMENT_STARTED_AT = "PaymentStartedAt"
        PAYMENT_CLOSED_AT = "PaymentClosedAt"
        HSN_CODE = "HsnCode"
        UNIT_PRICE_TYPE_ID = "UnitPriceTypeId"
        UNIT_PRICE_VALUE = "UnitPriceValue"
        VALIDITY_DAYS = "ValidityDays"


class ProductExtendedAttribute(BaseExtendedAttribute):
    """Model representing extended attributes for a product."""

    __collection__ = "productextendedattributes"

    class Keys:
        ALLOW_PAYMENT_METHOD = "AllowPaymentMethod"
        RAZORPAY_ADDON_ITEM = "RazorpayAddonItem"
        RAZORPAY_SUBSCRIPTION_PLAN = "RazorpaySubscriptionPlan"
        SUBSCRIPTION_CANCEL_REASON = "SubscriptionCancelReason"
        SUBSCRIPTION_SCREEN_BG_URL = "SubscriptionScreenBgUrl"
        SUBSCRIPTION_SCREEN_VIDEO_URL = "SubscriptionScreenVideoUrl"
        SUBSCRIPTION_TRIAL_CONFIRM_DIALOG_ENABLED = (
            "SubscriptionTrialConfirmDialogEnabled"
        )
        SUBSCRIPTION_MANAGE_TYPE_ID = "SubscriptionManageTypeId"
        PLAN_TRIAL_HEROIMAGE_URL = "PlanTrialHeroImageUrl"


class ProductTax(SoftDeletedEntity, AuditableEntity):
    """Model representing the relationship between a product and its associated tax information."""

    __collection__ = "producttaxes"

    country_id: UniqueId = Field(
        ..., description="ID of the country to which the tax rule applies."
    )
    product_id: UniqueId = Field(..., description="ID of the associated product.")
    tax_id: Optional[UniqueId] = Field(
        default=None, description="ID of the specific tax applied to the product."
    )
    tax_group_id: Optional[UniqueId] = Field(
        default=None, description="ID of the tax group, if applicable."
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether this product-tax relationship is currently active.",
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        COUNTRY_ID = "CountryId"
        PRODUCT_ID = "ProductId"
        TAX_ID = "TaxId"
        TAX_GROUP_ID = "TaxGroupId"
        IS_ACTIVE = "IsActive"


class ProductPrice(SoftDeletedEntity, AuditableEntity):
    """Model representing the price details and payment status of a product."""

    __collection__ = "productprices"

    product_id: UniqueId = Field(..., description="ID of the associated product.")
    country_ids: List[UniqueId] = Field(
        default_factory=list,
        description="List of country IDs where the price is applicable.",
    )
    plan_id: Optional[UniqueId] = Field(
        default=None, description="ID of the plan linked with this price, if any."
    )
    sale_price: int = Field(
        default=0,
        description="Sale price in the smallest currency unit (e.g., paise or cents).",
    )
    started_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when the price became effective."
    )
    expired_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when the price expired."
    )
    allow_offers: bool = Field(
        default=True, description="True if offers are allowed on this product."
    )
    allow_referrals: bool = Field(
        default=True,
        description="True if referral discounts are allowed on this product.",
    )
    unit_price_value: float = Field(
        default=0.0,
        description="Unit price value based on selected unit pricing strategy.",
    )
    external_id: Optional[str] = Field(
        default=None, description="External system reference ID for this price."
    )
    is_active: bool = Field(
        default=True, description="True if the price is currently active."
    )
    visibility_id: int = Field(
        default=Visibility.PUBLIC.value,
        description="Visibility status identifier (e.g., draft, live).",
    )

    @property
    def visibility(self) -> Visibility:
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, _visibility: Visibility):
        self.visibility_id = _visibility.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        PRODUCT_ID = "ProductId"
        COUNTRY_IDS = "CountryIds"
        PLAN_ID = "PlanId"
        SALE_PRICE = "SalePrice"
        STARTED_AT = "StartedAt"
        EXPIRED_AT = "ExpiredAt"
        ALLOW_OFFERS = "AllowOffers"
        ALLOW_REFERRALS = "AllowReferrals"
        UNIT_PRICE_VALUE = "UnitPriceValue"
        EXTERNAL_ID = "ExternalId"
        IS_ACTIVE = "IsActive"
        VISIBILITY_ID = "VisibilityId"


class ProductPlan(SoftDeletedEntity, AuditableEntity):
    """Model representing the details and pricing for a product plan."""

    __collection__ = "productplans"

    product_id: UniqueId = Field(
        ..., description="Unique identifier for the associated product."
    )
    country_ids: List[UniqueId] = Field(
        default_factory=list,
        description="List of country IDs where the plan is available.",
    )
    title: str = Field(..., description="Title or name of the product plan.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the product plan."
    )
    is_default: bool = Field(
        default=False,
        description="Indicates whether this is the default plan for the product.",
    )
    is_trial: bool = Field(
        default=False, description="Indicates if this is a trial plan."
    )
    linked_plan_id: Optional[UniqueId] = Field(
        default=None, description="Linked plan ID to activate after trial expiration."
    )
    external_id: Optional[str] = Field(
        default=None, description="External system reference for the product plan."
    )
    marked_price: int = Field(
        default=0, description="Original marked price in the smallest currency unit."
    )
    sale_price: Optional[int] = Field(
        default=None, description="Discounted sale price (in smallest currency unit)."
    )
    unit_price_value: Optional[float] = Field(
        default=None, description="Unit price value used for calculation."
    )
    billing_interval: Optional[int] = Field(
        default=None, description="Interval in days for billing cycle."
    )
    billing_period_id: Optional[int] = Field(
        default=None,
        description="Identifier for the billing period (e.g., Day, Week, Month).",
    )
    billing_cycle_count: Optional[int] = Field(
        default=None, description="Number of billing cycles in the plan."
    )
    validity: Optional[int] = Field(
        default=None, description="Plan validity duration in days."
    )
    buffer_validity: Optional[int] = Field(
        default=None, description="Additional buffer days added to validity."
    )
    allow_offers: bool = Field(
        default=True, description="Indicates if offers and promotions are applicable."
    )
    allow_referrals: bool = Field(
        default=True, description="Indicates if referrals and discounts are available."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order of plans in a list."
    )
    sales_count: int = Field(
        default=0, description="Total number of purchases for this plan."
    )
    sales_amount: int = Field(
        default=0,
        description="Total revenue generated from this plan (in smallest currency unit).",
    )
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Current visibility status of the plan.",
    )
    is_published: bool = Field(
        default=False,
        description="Indicates if the product plan is published and visible.",
    )
    published_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the product plan was published."
    )
    published_by: Optional[UniqueId] = Field(
        default=None,
        description="User identifier of the person who published this plan.",
    )
    payment_started_at: Optional[datetime] = Field(
        default=None, description="Timestamp when payment started for this plan."
    )
    payment_closed_at: Optional[datetime] = Field(
        default=None, description="Timestamp when payment was completed for this plan."
    )

    @property
    def visibility(self) -> Visibility:
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, _visibility: Visibility):
        self.visibility_id = _visibility.value

    @property
    def billing_period(self) -> Optional[BillingPeriod]:
        return (
            BillingPeriod(self.billing_period_id)
            if self.billing_period_id is not None
            else None
        )

    @billing_period.setter
    def billing_period(self, period: Optional[BillingPeriod] = None):
        self.billing_period_id = period.value if period is not None else None

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database references and operations."""

        PRODUCT_ID = "ProductId"
        COUNTRY_IDS = "CountryIds"
        TITLE = "Title"
        DESCRIPTION = "Description"
        IS_DEFAULT = "IsDefault"
        IS_TRIAL = "IsTrial"
        LINKED_PLAN_ID = "LinkedPlanId"
        EXTERNAL_ID = "ExternalId"
        MARKED_PRICE = "MarkedPrice"
        SALE_PRICE = "SalePrice"
        BILLING_INTERVAL = "BillingInterval"
        BILLING_PERIOD_ID = "BillingPeriodId"
        BILLING_CYCLE_COUNT = "BillingCycleCount"
        UNIT_PRICE_VALUE = "UnitPriceValue"
        VALIDITY = "Validity"
        BUFFER_VALIDITY = "BufferValidity"
        ALLOW_OFFERS = "AllowOffers"
        ALLOW_REFERRALS = "AllowReferrals"
        SORTING_ORDER = "SortingOrder"
        SALES_COUNT = "SalesCount"
        SALES_AMOUNT = "SalesAmount"
        VISIBILITY_ID = "VisibilityId"
        IS_PUBLISHED = "IsPublished"
        PUBLISHED_AT = "PublishedAt"
        PUBLISHED_BY = "PublishedBy"
        PAYMENT_STARTED_AT = "PaymentStartedAt"
        PAYMENT_CLOSED_AT = "PaymentClosedAt"


class ProductAttachProduct(SoftDeletedEntity, AuditableEntity):
    """Model representing the association between products."""

    __collection__ = "productattachproducts"

    product_id: UniqueId = Field(..., description="ID of the primary product.")
    country_ids: List[UniqueId] = Field(
        default_factory=list,
        description="List of country IDs where the attachment is applicable.",
    )
    attached_product_id: UniqueId = Field(
        ..., description="ID of the product being attached."
    )
    attached_product_type_id: int = Field(
        default=ProductType.UNKNOWN.value,
        description="Type identifier of the attached product.",
    )
    is_free: bool = Field(
        default=False,
        description="Indicates whether the attached product is free of charge.",
    )
    plan_id: Optional[UniqueId] = Field(
        default=None,
        description="ID of the plan for the attached product, if applicable.",
    )
    sale_price: Optional[int] = Field(
        default=None,
        description="Sale price for the attached product (in the smallest currency unit).",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the attachment is currently active.",
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        PRODUCT_ID = "ProductId"
        ATTACHED_PRODUCT_ID = "AttachedProductId"
        IS_ACTIVE = "IsActive"


class RazorpayPlanAddonItem(EntityBaseModel):
    """
    Represents an individual add-on item for a Razorpay subscription plan.

    Attributes:
        item_id (str): The unique identifier for the add-on item.
        quantity (int): The number of units for the add-on item.
        amount (int): The amount for the add-on item.
        gateway_ids (List[UniqueId]): List of gateway identifiers (ObjectId) associated with the item.
    """

    item_id: str = Field(..., description="The unique identifier for the add-on item.")
    quantity: int = Field(..., description="The number of units for the add-on item.")
    amount: int = Field(..., description="The amount for the add-on item.")
    gateway_ids: List[UniqueId] = Field(
        ...,
        description="List of gateway identifiers (ObjectId) associated with the item.",
    )


class RazorpayPlan(EntityBaseModel):
    """
    Represents a Razorpay subscription plan along with its associated add-on items.

    Attributes:
        plan_id (str): The unique identifier for the Razorpay subscription plan.
        amount (int): The amount for the subscription plan.
        gateway_ids (List[UniqueId]): List of gateway identifiers (ObjectId) processing this plan.
        addon_items (List[RazorpayPlanAddonItem]): A list of add-on items associated with the plan.
    """

    plan_id: str = Field(
        ..., description="The unique identifier for the Razorpay subscription plan."
    )
    amount: int = Field(..., description="The amount for the subscription plan.")
    gateway_ids: List[UniqueId] = Field(
        ...,
        description="List of gateway identifiers (ObjectId) processing this plan.",
    )
    addon_items: Optional[List[RazorpayPlanAddonItem]] = Field(
        default=None,
        description="A list of add-on items associated with the plan.",
    )


class AllowPaymentMethod(EntityBaseModel):
    """Model representing allowed payment methods with ordering."""

    method_id: int = Field(..., description="Identifier for the payment method.")
    sort_order: int = Field(
        default=0, description="Display order for the payment method."
    )

    @property
    def method(self) -> PaymentMethod:
        return PaymentMethod(self.method_id)

    @method.setter
    def method(self, method: PaymentMethod):
        self.method_id = method.value


class CancelReason(EntityBaseModel):
    """Model representing cancellation reason with ordering."""

    reason: str = Field(..., description="The cancellation reason text.")
    sort_order: int = Field(
        default=0, description="Display order for the cancellation reason."
    )
