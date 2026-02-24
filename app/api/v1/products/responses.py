from typing import List, Optional
from pydantic import Field, PrivateAttr
from ....schemas.responses import BaseResponse
from ....schemas.enums import TaxType


class TaxItem(BaseResponse):
    """Represents a tax item with its details."""

    id: str = Field(..., description="Unique identifier for the tax item.")
    title: str = Field(..., description="Name of the tax item.")
    percentage: float = Field(
        ..., ge=0, le=100, description="Tax percentage applied to the item."
    )


class SubscriptionPlanTrialDetail(BaseResponse):
    """Represents details about the trial period for a subscription plan."""

    id: str = Field(..., description="ID of the trial plan.")
    title: str = Field(..., description="Title of the trial plan.")
    description: Optional[str] = Field(
        default=None, description="Description of the trial plan."
    )
    validity: int = Field(..., description="Duration of the trial period in days.")
    price: int = Field(..., description="Price of the trial plan, if applicable.")
    pricing_id: Optional[str] = Field(
        default=None, description="ID of the associated trial pricing."
    )
    tax_amount: Optional[int] = Field(
        default=None, description="Total tax amount for the trial plan."
    )


class SubscriptionPlanItem(BaseResponse):
    """Represents a subscription plan with pricing, discounts, and trial details."""

    _linked_plan_id: Optional[str] = PrivateAttr(None)

    id: str = Field(..., description="Unique identifier for the subscription plan.")
    title: str = Field(..., description="Name of the subscription plan.")
    description: Optional[str] = Field(
        default=None, description="Additional details about the subscription plan."
    )
    pricing_id: Optional[str] = Field(
        default=None, description="Identifier for the associated pricing."
    )
    marked_price: int = Field(
        default=0, description="Original listed price of the plan."
    )
    sale_price: int = Field(default=0, description="Discounted sale price of the plan.")
    unit_price_detail: Optional[str] = Field(
        default=None, description="Information about unit pricing."
    )
    has_discount: bool = Field(
        default=False,
        description="Indicates whether the plan is available at a discount.",
    )
    discount_amount: Optional[int] = Field(
        default=None, description="Absolute discount amount applied to the plan."
    )
    discount_percentage: Optional[float] = Field(
        default=None, description="Percentage discount applied to the plan."
    )
    validity: Optional[int] = Field(
        default=None, description="Plan validity duration in days."
    )
    has_trial: bool = Field(
        default=False, description="Indicates whether the plan includes a trial period."
    )
    trial_detail: Optional[SubscriptionPlanTrialDetail] = Field(
        default=None, description="Details about the trial period, if applicable."
    )
    allow_coupons: bool = Field(
        default=False,
        description="Indicates whether coupons can be applied to this plan.",
    )
    allow_referrals: bool = Field(
        default=False,
        description="Indicates whether referrals are allowed for this plan.",
    )
    tax_amount: Optional[int] = Field(
        default=None, description="Total tax amount applicable to the subscription."
    )

    @property
    def linked_plan_id(self) -> Optional[str]:
        return self._linked_plan_id

    @linked_plan_id.setter
    def linked_plan_id(self, plan_id) -> None:
        self._linked_plan_id = plan_id

    @property
    def is_trail(self) -> bool:
        return self.linked_plan_id is not None and len(self.linked_plan_id) == 24


class SubscriptionPlanResponse(BaseResponse):
    """Response model for subscription plans, including plan details, terms, and policies."""

    title: str = Field(
        default="प्रीमियम फीचर: स्टाइलिश नाम और फोटो",
        description="Title displayed for premium subscription plans.",
    )
    free_title: str = Field(
        default="फ्री: बिना फोटो के",
        description="Title displayed for free subscription plans.",
    )
    refund_url_text: Optional[str] = Field(
        default="Refund and Cancellation",
        description="Text displayed for the refund policy link.",
    )
    terms_text: Optional[str] = Field(
        default="Cancel anytime. Subscription auto-renews. Read more about",
        description="Brief description of the subscription terms and conditions.",
    )
    screen_bg_url: Optional[str] = Field(
        default=None, description="Background image url used in screen."
    )
    plans: List[SubscriptionPlanItem] = Field(
        default_factory=list, description="List of available subscription plans."
    )
    product_id: str = Field(..., description="Identifier of the associated product.")
    product_title: Optional[str] = Field(
        default=None, description="Identifier of the associated product."
    )
    country_id: str = Field(
        ...,
        description="Identifier of the country where the subscription is available.",
    )
    show_taxes: bool = Field(
        default=False, description="Indicates whether applicable taxes are displayed."
    )
    tax_type: TaxType = Field(
        default=TaxType.INCLUDED,
        description="Specifies how taxes are applied to the subscription.",
    )
    taxes: List[TaxItem] = Field(
        default_factory=list, description="List of applicable tax items."
    )
