from pydantic import Field
from typing import List, Optional

from ....core.base import UniqueId
from ....schemas.commands import BaseCommand
from ....data.models.product import ProductType
from ....schemas.enums import UnitPriceType


class ValidateCartSubscriptionDetail(BaseCommand):
    """Details required for validating a subscription in the cart."""

    product_id: UniqueId = Field(..., description="ID of the selected product.")
    plan_id: UniqueId = Field(..., description="ID of the selected subscription plan.")
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the selected pricing, if applicable."
    )
    trial_plan_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial plan, if applicable."
    )
    trial_pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial pricing, if applicable."
    )


class ValidateCartProductItem(BaseCommand):
    """Details of an individual product to validate within the cart."""

    type_id: int = Field(..., description="Type of the product.")
    id: UniqueId = Field(..., description="Identifier for the product.")

    @property
    def product_type(self) -> ProductType:
        return ProductType(self.type_id)

    @product_type.setter
    def product_type(self, _type: ProductType):
        self.type_id = _type.value


class ValidateCartCommand(BaseCommand):
    """Command to validate a cart with required details for subscriptions, products, and optional discounts."""

    type_id: int = Field(
        UnitPriceType.SUBSCRIPTION,
        description="Type of validation, defaults to Subscription.",
    )
    country_id: UniqueId = Field(..., description="Identifier for the user's country.")
    subscription_detail: Optional[ValidateCartSubscriptionDetail] = Field(
        default=None, description="Details for validating the subscription in the cart."
    )
    products: Optional[List[ValidateCartProductItem]] = Field(
        default=None, description="Optional list of products to validate in the cart."
    )
    coupon_ids: Optional[List[str]] = Field(
        default=None, description="Optional list of applied coupon identifiers."
    )
    referral_id: Optional[UniqueId] = Field(
        default=None, description="Optional referral identifier."
    )
    billing_address_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique ID of the billing address associated with the order",
    )
    shipping_address_id: Optional[UniqueId] = Field(
        default=None, description="Unique ID of the shipping address for delivery"
    )

    @property
    def cart_type(self) -> UnitPriceType:
        return UnitPriceType(self.type_id)

    @cart_type.setter
    def cart_type(self, _type: UnitPriceType):
        self.type_id = _type.value


class CartSuccessCommand(BaseCommand):
    signature: str = Field(...)
    payment_id: UniqueId = Field(...)
    order_id: Optional[UniqueId] = Field(default=None)
    subscription_id: Optional[UniqueId] = Field(default=None)
