from typing import List, Optional
from pydantic import BaseModel, Field
from ...data.models.product import ProductType, ProductExtendedAttribute
from ...core.base import UniqueId
from ...schemas.enums import (
    BillingPeriod,
    UnitPriceType,
    TaxType,
    FeeType,
    FeeAppliedType,
)


class ProductTaxItem(BaseModel):
    id: UniqueId = Field(..., description="Unique identifier for the tax item")
    title: str = Field(..., description="Title or name of the tax item")
    percentage: float = Field(..., description="Tax percentage to be applied")
    description: Optional[str] = Field(
        default=None, description="Optional description or note about the tax item"
    )


class ValidateProductRequest(BaseModel):
    """
    Represents a request to validate a product with optional plan and pricing details.
    """

    id: UniqueId = Field(
        ..., description="Unique identifier of the product to be validated."
    )
    plan_id: Optional[UniqueId] = Field(
        default=None, description="Plan ID if the product is a subscription."
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Pricing ID associated with the product."
    )


class ValidateProductResponse(BaseModel):
    """
    Represents validated pricing, tax, discount, and fee breakdown
    for a specific product after processing all pricing rules.
    All monetary fields are represented in the smallest currency unit
    (e.g., paise for INR, cents for USD).
    """

    # --- Product Identification ---
    id: UniqueId = Field(..., description="Unique identifier of the product.")
    type: ProductType = Field(
        ..., description="Type of the product (e.g., subscription, one-time)."
    )
    parent_id: Optional[UniqueId] = Field(
        default=None,
        description="Parent product ID if this is a variant or part of a bundle.",
    )
    plan_id: Optional[UniqueId] = Field(
        default=None, description="Plan ID if the product is a subscription."
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="Pricing ID associated with the product."
    )
    is_addon: bool = Field(
        default=False,
        description="Indicates if this product is an add-on to another product.",
    )
    linked_plan_id: Optional[UniqueId] = Field(
        default=None, description="Linked plan ID to activate after trial expiration."
    )

    # --- Product Details ---
    sku: Optional[str] = Field(
        default=None,
        description="Stock Keeping Unit identifier for inventory and tracking.",
    )
    name: str = Field(..., description="Name/title of the product.")
    plan_title: Optional[str] = Field(
        default=None, description="Title of the plan if applicable."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of the product."
    )
    is_trial: bool = Field(
        default=False,
        description="Indicates if this product is currently in a trial period.",
    )

    # --- Billing Information ---
    billing_period: Optional[BillingPeriod] = Field(
        default=None, description="Billing period unit (e.g., monthly, yearly)."
    )
    billing_interval: Optional[int] = Field(
        default=None, description="Number of billing periods between each charge."
    )
    billing_cycle_count: Optional[int] = Field(
        default=None, description="Total billing cycles (None means indefinite)."
    )
    validity_days: Optional[int] = Field(
        default=None, description="Total validity period in days for the product."
    )
    buffer_validity_days: Optional[int] = Field(
        default=None, description="Additional buffer days after the primary validity."
    )

    # --- Pricing ---
    unit_price: Optional[int] = Field(
        default=None, description="Price per unit (in smallest currency unit)."
    )
    unit_price_type: Optional[UnitPriceType] = Field(
        default=None, description="Unit for unit price calculation (e.g., 'ml', 'pcs')."
    )
    marked_price: int = Field(
        default=0, description="Original marked price before discounts."
    )
    sale_price: int = Field(
        default=0,
        description="Final selling price after discounts but before tax and fees.",
    )

    # --- Tax Details ---
    tax_type: TaxType = Field(
        default=TaxType.INCLUDED,
        description="How tax is applied (included or excluded).",
    )
    tax_hsn_code: Optional[str] = Field(
        default=None, description="HSN code for tax classification."
    )

    # --- Fees ---
    fee_type: Optional[FeeType] = Field(
        default=None,
        description="Type of fee applied: 0=None, 100=Percentage, 200=Flat amount.",
    )
    fee_applied_type: Optional[FeeAppliedType] = Field(
        default=None,
        description="When the fee is applied: 0=None, 100=Included, 200=Excluded.",
    )
    fee_percent: Optional[float] = Field(
        default=None,
        description="Percentage used to calculate the fee if fee_type is percentage.",
    )
    fee_price: Optional[int] = Field(
        default=None, description="Flat fee amount added if fee_type is flat amount."
    )

    attributes: Optional[List[ProductExtendedAttribute]] = Field(
        default=None, description="List of extended attributes for the product."
    )
