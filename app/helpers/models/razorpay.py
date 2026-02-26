from copy import deepcopy
from datetime import datetime
from logging import getLogger
from typing import Any, List, Optional, Dict, Type, TypeVar
from pydantic import BaseModel, Field, ConfigDict
from pydantic.alias_generators import to_camel, to_snake
from ...core.base import UniqueId

_LOGGER = getLogger(__name__)


class _NoteAliasGenerator:
    def __init__(self, validation_alias, serialization_alias):
        self.validation_alias = validation_alias
        self.serialization_alias = serialization_alias

    def __call__(self, string: str) -> str:
        return self.serialization_alias(string)


TNote = TypeVar("TNote", bound="RazorpayNote")


class RazorpayNote(BaseModel):
    """Base note model containing common Razorpay note fields."""

    model_config = ConfigDict(
        extra="allow",
        from_attributes=True,
        use_enum_values=True,
        populate_by_name=True,
        validate_default=True,
        alias_generator=_NoteAliasGenerator(
            validation_alias=to_snake,
            serialization_alias=to_camel,
        ),
    )

    gateway_id: UniqueId = Field(..., description="Identifier for the payment gateway.")
    package_name: Optional[str] = Field(
        default=None, description="Name of the package associated with the note."
    )
    user_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier of the user."
    )
    registered_phone_number: Optional[str] = Field(
        default=None, description="Registered phone number of the user."
    )
    registered_email_id: Optional[str] = Field(
        default=None, description="Registered email ID of the user."
    )

    @classmethod
    def from_rzp_notes(cls: Type[TNote], notes: Dict[str, Any]) -> Optional[TNote]:
        """Create an instance from a Razorpay notes dictionary, returning None on failure."""
        try:
            # Convert camelCase keys to snake_case
            snake_notes = {to_snake(k): v for k, v in notes.items()}

            # Collect all annotations from cls and base classes
            all_annotations = {}
            for base in reversed(
                cls.__mro__
            ):  # reversed so base classes first (optional)
                all_annotations.update(getattr(base, "__annotations__", {}))

            # Extract only known fields without modifying the original dict
            known_fields = {
                f: snake_notes[f] for f in all_annotations if f in snake_notes
            }
            instance = cls(**known_fields)

            # Add dynamic attributes (optional)
            for key, value in snake_notes.items():
                if key not in known_fields:
                    instance.add(key, value)

            return instance
        except Exception as e:
            _LOGGER.exception(f"Failed to create {cls.__name__} instance")
            return None

    def to_rzp_notes(self) -> Dict[str, str]:
        """Convert the instance to a Razorpay-compatible notes dictionary, including subclass fields."""
        # Use __annotations__ to capture all declared fields, including those in subclasses
        declared_fields = set(self.__class__.__annotations__.keys())

        # Include only fields with non-None values, using aliases
        model_data = {
            key: str(value)
            for key, value in self.model_dump(exclude_none=True, by_alias=True).items()
        }

        # Add dynamic attributes that are not part of declared fields
        dynamic_attrs = {
            to_camel(key): str(value)
            for key, value in self.__dict__.items()
            if value is not None and key not in declared_fields
        }
        return {**model_data, **dynamic_attrs}

    def add(self, key: str, val: str) -> None:
        if not isinstance(key, str) or not isinstance(val, str):
            raise TypeError("Both key and val must be strings")
        if key in self.__dict__:
            raise AttributeError(f"Attribute '{key}' already exists")
        self.__dict__[key] = val

    def clone(self) -> "RazorpayNote":
        """Create a deep copy of the current instance"""
        return deepcopy(self)


class RazorpaySubscriptionPlanNote(RazorpayNote):
    """Notes specific to a Razorpay subscription plan."""

    product_id: UniqueId = Field(..., description="ID of the associated product.")
    plan_id: UniqueId = Field(..., description="ID of the ProductPlan item.")
    parent_id: Optional[UniqueId] = Field(
        default=None,
        description="ID of the parent product plan (e.g., Pricing Option).",
    )
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the pricing option or details."
    )


class RazorpaySubscriptionNote(RazorpayNote):
    """Notes specific to a Razorpay subscription."""

    plan_id: UniqueId = Field(..., description="ID of the subscription plan.")
    product_id: UniqueId = Field(..., description="ID of the associated product.")
    subscription_id: UniqueId = Field(..., description="ID of the subscription.")
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated pricing option."
    )
    trial_plan_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial plan, if applicable."
    )
    trial_pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial pricing, if applicable."
    )
    has_auth_payment: bool = Field(
        default=False, description="Whether subscription has authorized payment."
    )


class RazorpaySubscriptionPaymentNote(RazorpayNote):
    """Notes specific to a Razorpay subscription payment."""

    plan_id: UniqueId = Field(..., description="ID of the subscription plan.")
    product_id: UniqueId = Field(..., description="ID of the associated product.")
    subscription_id: UniqueId = Field(..., description="ID of the subscription.")
    pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated pricing option."
    )
    trial_plan_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial plan, if applicable."
    )
    trial_pricing_id: Optional[UniqueId] = Field(
        default=None, description="ID of the associated trial pricing, if applicable."
    )
    is_auth_payment: bool = Field(
        default=False,
        description="Indicates if the payment is an authentication payment.",
    )
    order_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier for the associated order."
    )
    payment_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier for the associated payment."
    )


class RazorpaySubscriptionRefundNote(RazorpaySubscriptionPaymentNote):
    """Notes specific to a Razorpay subscription refund."""

    refund_id: UniqueId = Field(
        ..., description="Unique identifier for the associated refund."
    )


class RazorpayCreateSubscription(BaseModel):
    """Represents the payload to create a Razorpay subscription."""

    plan_id: str = Field(..., description="ID of the Razorpay subscription plan.")
    total_count: int = Field(
        ..., description="Total billing cycles for the subscription."
    )
    quantity: int = Field(default=1, description="Number of plan units. Default is 1.")
    notes: Optional[RazorpaySubscriptionNote] = Field(
        default=None, description="Custom notes for the subscription."
    )
    start_at: Optional[datetime] = Field(
        default=None, description="Start time of the subscription (Unix timestamp)."
    )
    addons: Optional[List[Any]] = Field(
        default=None, description="Addon items attached to the subscription."
    )

    def add_addon(
        self,
        name: Optional[str] = None,
        amount: Optional[int] = None,
        currency: Optional[str] = "INR",
        item_id: Optional[str] = None,
        quantity: Optional[int] = 1,
    ) -> None:
        """
        Adds an addon item to the subscription.

        If `item_id` is provided, adds item_id and quantity.
        Otherwise, adds name, amount, and currency (defaults to INR).
        """
        if self.addons is None:
            self.addons = []

        if item_id:
            self.addons.append({"itemId": item_id, "quantity": quantity})
        else:
            self.addons.append(
                {"name": name, "amount": amount, "currency": currency or "INR"}
            )
