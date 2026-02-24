from enum import Enum
from typing import Optional


class Platform(Enum):
    """
    Enum representing supported application platforms.

    Numeric values are grouped to simplify categorization and future expansion.

    Attributes:
        UNKNOWN (int): Default value used when platform is not specified (value=0).
        COMMON (int): Shared configuration applicable across all platforms (value=100).
        ANDROID (int): Android mobile application (value=101).
        IOS (int): iOS mobile application (value=102).
        WEBADMIN (int): Web-based administrative dashboard (value=103).
        SYSTEM (int): Internal system or backend-only configuration (value=200).
    """

    UNKNOWN = 0
    COMMON = 100
    ANDROID = 101
    IOS = 102
    WEBADMIN = 103
    SYSTEM = 200


class AuthProvider(Enum):
    """
    Enum representing the type of authentication provider.

    This enum is used to specify the authentication provider being used for login or authorization.

    Attributes:
        Default (int): Represents the default authentication provider (value 100).
        Google (int): Represents the Google authentication provider (value 200).
        Facebook (int): Represents the Facebook authentication provider (value 201).
    """

    DEFAULT = 100
    GOOGLE = 200
    FACEBOOK = 201


class Environment(Enum):
    """
    Enum representing deployment environments.

    Helps configure and differentiate behavior based on the deployment stage.

    Attributes:
        DEVELOPMENT (int): Development environment for local testing (value=100).
        STAGING (int): Staging or pre-production environment (value=101).
        PRODUCTION (int): Production environment (value=200).
    """

    DEVELOPMENT = 100
    STAGING = 101
    PRODUCTION = 200


class Visibility(Enum):
    """
    Enum defining visibility levels for entities such as content or resources.

    Attributes:
        PUBLIC (int): Accessible by everyone (value=1).
        UNLISTED (int): Not publicly listed but accessible via direct reference (value=2).
        PRIVATE (int): Restricted to the owner or specific users (value=3).
        DRAFT (int): Unpublished or incomplete, visible only to the creator (value=4).
        PURCHASED (int): Accessible only to users who have purchased or subscribed (value=5).
        BANNED (int): Restricted or prohibited from access (value=9).
    """

    PUBLIC = 1
    UNLISTED = 2
    PRIVATE = 3
    DRAFT = 4
    PURCHASED = 5
    BANNED = 9


class SortingOrder(Enum):
    """
    Enum representing sorting orders for queries or content rendering.

    Attributes:
        DESCENDING (int): Sort items in descending order (value=1).
        ASCENDING (int): Sort items in ascending order (value=2).
    """

    DESCENDING = 1
    ASCENDING = 2


class FeeType(Enum):
    """
    Enum representing different types of fee calculation methods.

    Attributes:
        AMOUNT (int): Fixed amount fee calculation (value=100).
        PERCENTAGE (int): Percentage-based fee calculation (value=200).
    """

    AMOUNT = 100
    PERCENTAGE = 200


class FeeAppliedType(Enum):
    """
    Enum representing how fees are applied to the base amount.

    Attributes:
        INCLUDED (int): Fee is included in the displayed price (value=100).
        EXCLUDED (int): Fee is added on top of the displayed price (value=200).
    """

    INCLUDED = 100
    EXCLUDED = 200


class PaymentMethod(Enum):
    """
    Enum representing available payment methods for transactions.

    Attributes:
        UNKNOWN (int): Unknown or unspecified payment method (value=0).
        CARD (int): Credit or debit card payment (value=100).
        UPI (int): Unified Payments Interface payment (value=101).
        NET_BANKING (int): Net banking or online banking payment (value=102).
        WALLET (int): Digital wallet payment (value=103).
        EMI (int): Equated Monthly Installment payment (value=104).
    """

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


class TaxType(Enum):
    """
    Enum representing how taxes are applied to pricing.

    Attributes:
        INCLUDED (int): Tax is included in the displayed price (value=100).
        EXCLUDED (int): Tax is added on top of the displayed price (value=101).
    """

    INCLUDED = 100
    EXCLUDED = 101


class ModeOfPayment(Enum):
    """
    Enum representing different payment modes available for transactions.

    Attributes:
        UNKNOWN (int): Unknown or unspecified payment mode (value=0).
        PAYMENT_GATEWAY (int): Online payment through payment gateway (value=100).
        CASH_ON_DELIVERY (int): Cash payment upon delivery (value=200).
        BACKEND_ORDER (int): Order created through backend system (value=201).
        API_ORDER (int): Order created through API integration (value=202).
    """

    UNKNOWN = 0
    PAYMENT_GATEWAY = 100
    CASH_ON_DELIVERY = 200
    BACKEND_ORDER = 201
    API_ORDER = 202


class UnitPriceType(Enum):
    """
    Enum representing different unit types for pricing calculations.

    Attributes:
        DAY (int): Price per day unit (value=100).
        PIECE (int): Price per piece unit (value=200).
        GRAM (int): Price per gram unit (value=300).
        MILLILITER (int): Price per milliliter unit (value=400).
        METER (int): Price per meter unit (value=500).
    """

    SUBSCRIPTION = 0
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


class BillingPeriod(Enum):
    """
    Enum representing different billing periods for subscriptions.

    Attributes:
        DAILY (int): Daily billing cycle (value=100).
        WEEKLY (int): Weekly billing cycle (value=102).
        MONTHLY (int): Monthly billing cycle (value=103).
        YEARLY (int): Yearly billing cycle (value=110).
    """

    DAILY = 100
    WEEKLY = 102
    MONTHLY = 103
    YEARLY = 110


class FontStyle(Enum):
    NORMAL = 100  # Standard upright font style
    ITALIC = 101  # Slanted font style for emphasis


class FontWeight(Enum):
    THIN = 100  # Ultra-thin weight (100)
    EXTRA_LIGHT = 200  # Extra-light weight (200)
    LIGHT = 300  # Light weight (300)
    NORMAL = 400  # Regular/normal weight (400)
    MEDIUM = 500  # Medium weight (500)
    SEMI_BOLD = 600  # Semi-bold weight (600)
    BOLD = 700  # Bold weight (700)
    EXTRA_BOLD = 800  # Extra-bold weight (800)
    BLACK = 900  # Black/heavy weight (900)


class Gender(Enum):
    """
    Enum representing different gender identities.
    Attributes:
        MALE (int): Male gender (value=100).
        FEMALE (int): Female gender (value=200).
        OTHER (int): Non-binary or other gender identities (value=300).
    """

    MALE = 100
    FEMALE = 200
    OTHER = 300


class AlertType(Enum):
    """
    Enum representing the type of system message.
    Attributes:
        ERROR (int): Indicates an error message (value 100).
        WARNING (int): Indicates a warning message (value 200).
        INFO (int): Indicates an informational message (value 300).
        SUCCESS (int): Indicates a success message (value 400).
    """

    ERROR = 100
    WARNING = 200
    INFO = 300
    SUCCESS = 400


class Availability(Enum):
    """
    Enum representing availability status.
    Attributes:
        ONLINE (int): Indicates the entity is online or available (value 100).
        OFFLINE (int): Indicates the entity is offline or unavailable (value 200).
        BUSY (int): Indicates the entity is busy or occupied (value 300).
    """

    ONLINE = 100
    OFFLINE = 200
    BUSY = 300


class ApiClient:
    def __init__(self, value):
        self.value = "value"

    UNKNOWN = "Unknown"


class PasswordFormat(Enum):
    CLEAR = "Clear"