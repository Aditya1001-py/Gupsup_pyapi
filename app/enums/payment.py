from enum import Enum
from typing import Optional


class ModeOfPayment(Enum):
    """Represents different payment modes available for transactions."""

    UNKNOWN = 0
    PAYMENT_GATEWAY = 100
    CASH_ON_DELIVERY = 200
    BACKEND_ORDER = 201
    API_ORDER = 202


class FeeType(Enum):
    AMOUNT = 100
    PERCENTAGE = 200


class FeeAppliedType(Enum):
    NONE = 0
    INCLUDED = 100
    EXCLUDED = 200


class UnitPriceType(Enum):
    DAY = 100
    PIECE = 200
    GRAM = 300
    MILLILITER = 400
    METER = 500

    def format_price(self, amount: Optional[float], symbol: str = "₹") -> Optional[str]:
        """Formats the price with currency and unit type."""
        if amount is None:
            return None

        unit_abbreviations = {
            UnitPriceType.DAY: "day",
            UnitPriceType.PIECE: "pcs",
            UnitPriceType.GRAM: "gm",
            UnitPriceType.MILLILITER: "ml",
            UnitPriceType.METER: "m",
        }
        return f"{symbol} {amount}/{unit_abbreviations[self]}"


class TaxType(Enum):
    INCLUDED = 100
    EXCLUDED = 101


class BillingPeriod(Enum):
    """Represents different billing periods for subscriptions."""

    DAILY = 100
    WEEKLY = 102
    MONTHLY = 103
    YEARLY = 110


class PaymentMethod(Enum):
    """Lists available payment methods."""

    UNKNOWN = 0
    CARD = 100
    UPI = 101
    NET_BANKING = 102
    WALLET = 103
    EMI = 104

    def to_rzp(self) -> str:
        return {
            PaymentMethod.CARD: "card",
            PaymentMethod.UPI: "upi",
            PaymentMethod.NET_BANKING: "netbanking",
            PaymentMethod.WALLET: "wallet",
            PaymentMethod.EMI: "emi",
        }.get(self, "")

    @classmethod
    def from_rzp(cls, method: Optional[str] = None) -> "PaymentMethod":
        """Converts a Razorpay method string to internal enum."""
        return (
            {
                "card": cls.CARD,
                "upi": cls.UPI,
                "netbanking": cls.NET_BANKING,
                "wallet": cls.WALLET,
                "emi": cls.EMI,
            }.get(method.lower(), cls.UNKNOWN)
            if method
            else cls.UNKNOWN
        )


class ValidateCartType(Enum):
    """Defines the types of validation for cart items."""

    PRODUCTS = 100
    SUBSCRIPTION = 101
