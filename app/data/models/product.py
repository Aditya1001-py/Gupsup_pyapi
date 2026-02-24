from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional
from dataclasses_json import LetterCase, dataclass_json
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, BaseExtendedAttribute
from ...schemas.enums import Visibility
from ...schemas.enums import (
    FeeType,
    FeeAppliedType,
    UnitPriceType,
    TaxType,
    BillingPeriod,
    PaymentMethod,
)
from ...core.base import UniqueId


class ProductType(Enum):
    UNKNOWN = 0
    SUBSCRIPTION = 100


class Product(SoftDeletedEntity):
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
    slug: Optional[str] = Field(
        default=None, description="SEO-friendly slug for product URL."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of the product."
    )
    external_id: Optional[UniqueId] = Field(
        default=None, description="External identifier for integrations or tracking."
    )
    content: Optional[str] = Field(
        default=None, description="Additional content or notes about the product."
    )
    marked_price: int = Field(
        default=0, description="Original listed price (in the smallest currency unit)."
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
    has_delivery: bool = Field(
        default=False, description="Indicates whether the product supports delivery."
    )
    visibility_id: int = Field(
        default=Visibility.DRAFT.value,
        description="Visibility status identifier (e.g., draft, live).",
    )
    is_new: bool = Field(default=False, description="Marks the product as newly added.")
    allow_offers: bool = Field(
        default=True,
        description="Indicates whether offers or discounts can be applied.",
    )
    allow_referrals: bool = Field(
        default=True, description="Indicates whether referral benefits can be applied."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the product was created.",
    )
    created_by: str = Field(..., description="User ID of the product creator.")
    is_published: bool = Field(
        default=False,
        description="Indicates if the product is published and available for users.",
    )
    published_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when the product was published."
    )
    published_by: Optional[str] = Field(
        default=None, description="User ID who published the product."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp of the last product modification."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User ID who last modified the product."
    )
    sorting_order: int = Field(
        default=0, description="Manual sorting order for display in listings."
    )
    sales_count: int = Field(
        default=0, description="Total quantity of product units sold."
    )
    sales_amount: int = Field(
        default=0,
        description="Total revenue from product sales (in the smallest currency unit).",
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

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        TYPE_ID = "TypeId"
        COUNTRY_IDS = "CountryIds"
        TITLE = "Title"
        SKU = "Sku"
        SLUG = "Slug"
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
        HAS_DELIVERY = "HasDelivery"
        VISIBILITY_ID = "VisibilityId"
        IS_NEW = "IsNew"
        ALLOW_OFFERS = "AllowOffers"
        ALLOW_REFERRALS = "AllowReferrals"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        IS_PUBLISHED = "IsPublished"
        PUBLISHED_AT = "PublishedAt"
        PUBLISHED_BY = "PublishedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        SORTING_ORDER = "SortingOrder"
        SALES_COUNT = "SalesCount"
        SALES_AMOUNT = "SalesAmount"
        TAX_TYPE_ID = "TaxTypeId"
        PAYMENT_STARTED_AT = "PaymentStartedAt"
        PAYMENT_CLOSED_AT = "PaymentClosedAt"
        HSN_CODE = "HsnCode"
        UNIT_PRICE_TYPE_ID = "UnitPriceTypeId"
        UNIT_PRICE_VALUE = "UnitPriceValue"


class ProductExtendedAttribute(BaseExtendedAttribute):
    """Model representing extended attributes for a product."""

    __collection__ = "productextendedattributes"

    class Keys:
        ALLOW_PAYMENT_METHODS = "AllowPaymentMethods"
        PHOTO_POSTER_TITLE_TEXT = "PhotoPosterTitleText"
        PHOTO_POSTER_FREE_TITLE_TEXT = "PhotoPosterFreeTitleText"
        VIDEO_POSTER_TITLE_TEXT = "VideoPosterTitleText"
        VIDEO_POSTER_FREE_TITLE_TEXT = "VideoPosterFreeTitleText"
        SUBSCRIPTION_SCREEN_BG_URL = "SubscriptionScreenBgUrl"
        RAZORPAY_SUBSCRIPTION_PLAN = "RazorpaySubscriptionPlan"
        RAZORPAY_ADDON_ITEM = "RazorpayAddonItem"
        SUBSCRIPTION_MANAGE_TYPE_ID = "SubscriptionManageTypeId"
        SUBSCRIPTION_CANCEL_REASON = "SubscriptionCancelReason"


class ProductTax(SoftDeletedEntity):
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
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when this tax entry was created.",
    )
    created_by: UniqueId = Field(
        ..., description="User ID who created this product-tax association."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp when the record was last modified."
    )
    modified_by: Optional[UniqueId] = Field(
        default=None, description="User ID who last modified this record."
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether this product-tax relationship is currently active.",
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        COUNTRY_ID = "CountryId"
        PRODUCT_ID = "ProductId"
        TAX_ID = "TaxId"
        TAX_GROUP_ID = "TaxGroupId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class ProductPrice(SoftDeletedEntity):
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
    sales_count: int = Field(
        default=0, description="Total number of successful sales under this pricing."
    )
    sales_amount: int = Field(
        default=0,
        description="Total revenue generated from this pricing (in smallest currency unit).",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when the price entry was created.",
    )
    created_by: UniqueId = Field(..., description="User ID who created this price entry.")
    modified_at: Optional[datetime] = Field(
        default=None, description="UTC timestamp of the last modification."
    )
    modified_by: Optional[UniqueId] = Field(
        default=None, description="User ID who last modified this price entry."
    )
    is_active: bool = Field(default=True, description="True if the price is currently active.")

    class Fields(SoftDeletedEntity.Fields):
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
        SALES_COUNT = "SalesCount"
        SALES_AMOUNT = "SalesAmount"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class ProductPlan(SoftDeletedEntity):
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
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp of record creation.",
    )
    created_by: str = Field(
        ..., description="User identifier of the person who created this plan."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the record was last modified."
    )
    modified_by: Optional[UniqueId] = Field(
        default=None,
        description="User identifier of the last person who modified the plan.",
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

    class Fields(SoftDeletedEntity.Fields):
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
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        PAYMENT_STARTED_AT = "PaymentStartedAt"
        PAYMENT_CLOSED_AT = "PaymentClosedAt"


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class RazorpayPlanAddonItemModel:
    """
    Represents an individual add-on item for a Razorpay subscription plan.
    Attributes:
        item_id (str): The unique identifier for the add-on item.
        quantity (int): The number of units for the add-on item.
    """

    item_id: str
    quantity: int
    amount: int
    gateway_ids: List[str] = field(default_factory=list)


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class RazorpayPlanModel:
    """
    Represents a Razorpay subscription plan along with its associated add-on items.

    Attributes:
        gateway_id (str): The identifier for the payment gateway processing this plan.
        plan_id (str): The unique identifier for the Razorpay subscription plan.
        addon_items (List[RazorpayPlanAddonItemModel]): A list of add-on items associated with the plan.
            Defaults to an empty list if no add-ons are included.
    """

    plan_id: str
    amount: int
    gateway_ids: List[str] = field(default_factory=list)
    addon_items: List[RazorpayPlanAddonItemModel] = field(default_factory=list)


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class AllowPaymentMethodModel:
    method_id: int
    order: int = 0

    @property
    def method(self) -> PaymentMethod:
        return PaymentMethod(self.method_id)

    @method.setter
    def method(self, method: PaymentMethod):
        self.method_id = method.value


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class CancelReasonModel:
    reason: str
    order: int = 0