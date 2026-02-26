from enum import Enum
from typing import Optional, List
from pydantic import Field

from ...core.base import UniqueId
from .base import SoftDeletedEntity, AuditableEntity


class Wallet(SoftDeletedEntity, AuditableEntity):
    """User wallet with balance, payout, and earning tracking."""

    __collection__ = "wallets"

    user_id: UniqueId = Field(..., description="User who owns this wallet.")
    balance: int = Field(
        default=0, description="Current balance in smallest currency unit."
    )
    coin_balance: int = Field(default=0, description="Current coin balance.")
    hold_balance: int = Field(
        default=0, description="Amount currently on hold (smallest currency unit)."
    )
    hold_coin_balance: int = Field(default=0, description="Coins currently on hold.")
    is_payout_threshold_enabled: bool = Field(
        default=False, description="Whether payout threshold is enforced."
    )
    payout_threshold_amount: Optional[int] = Field(
        default=None, description="Minimum balance required for payout."
    )
    is_payout_enabled: bool = Field(
        default=False, description="Whether payouts are enabled."
    )
    is_payout_account_linked: bool = Field(
        default=False, description="Whether a payout account is linked."
    )
    payout_account_id: Optional[UniqueId] = Field(
        default=None, description="Linked payout account identifier."
    )
    payout_account_change_request_id: Optional[UniqueId] = Field(
        default=None, description="Pending payout account change request."
    )
    has_custom_earning_coin_exchange_rate: bool = Field(
        default=False, description="Whether custom coin exchange rate is used."
    )
    earning_coin_exchange_rate: Optional[int] = Field(
        default=None, description="Custom coin-to-currency exchange rate."
    )
    total_payout_amount: int = Field(default=0, description="Total amount paid out.")
    last_payout_id: Optional[UniqueId] = Field(
        default=None, description="Most recent payout identifier."
    )
    total_earning_amount: int = Field(
        default=0, description="Total earnings accumulated."
    )
    last_month_earning_amount: int = Field(
        default=0, description="Previous month's earnings."
    )
    this_month_earning_amount: int = Field(
        default=0, description="Current month's earnings."
    )
    total_coin_purchase: int = Field(default=0, description="Total coins purchased.")
    last_month_coin_purchase: int = Field(
        default=0, description="Previous month's coin purchase."
    )
    this_month_coin_purchase: int = Field(
        default=0, description="Current month's coin purchase."
    )
    last_coin_purchase_order_id: Optional[UniqueId] = Field(
        default=None, description="Most recent coin purchase order."
    )

    @property
    def available_balance(self) -> int:
        """Returns the available balance after accounting for holds."""
        return self.balance - self.hold_balance

    @property
    def available_coin_balance(self) -> int:
        """Returns the available coin balance after accounting for holds."""
        return self.coin_balance - self.hold_coin_balance

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Wallet model."""

        USER_ID = "UserId"
        BALANCE = "Balance"
        COIN_BALANCE = "CoinBalance"
        HOLD_BALANCE = "HoldBalance"
        HOLD_COIN_BALANCE = "HoldCoinBalance"
        IS_PAYOUT_THRESHOLD_ENABLED = "IsPayoutThresholdEnabled"
        PAYOUT_THRESHOLD_AMOUNT = "PayoutThresholdAmount"
        IS_PAYOUT_ENABLED = "IsPayoutEnabled"
        IS_PAYOUT_ACCOUNT_LINKED = "IsPayoutAccountLinked"
        PAYOUT_ACCOUNT_ID = "PayoutAccountId"
        PAYOUT_ACCOUNT_CHANGE_REQUEST_ID = "PayoutAccountChangeRequestId"
        HAS_CUSTOM_EARNING_COIN_EXCHANGE_RATE = "HasCustomEarningCoinExchangeRate"
        EARNING_COIN_EXCHANGE_RATE = "EarningCoinExchangeRate"
        TOTAL_PAYOUT_AMOUNT = "TotalPayoutAmount"
        LAST_PAYOUT_ID = "LastPayoutId"
        TOTAL_EARNING_AMOUNT = "TotalEarningAmount"
        LAST_MONTH_EARNING_AMOUNT = "LastMonthEarningAmount"
        THIS_MONTH_EARNING_AMOUNT = "ThisMonthEarningAmount"
        TOTAL_COIN_PURCHASE = "TotalCoinPurchase"
        LAST_MONTH_COIN_PURCHASE = "LastMonthCoinPurchase"
        THIS_MONTH_COIN_PURCHASE = "ThisMonthCoinPurchase"
        LAST_COIN_PURCHASE_ORDER_ID = "LastCoinPurchaseOrderId"


class WalletTransactionType(Enum):
    """
    Transaction type for wallet operations.

    Attributes:
        CREDIT (int): Amount/coins added to wallet (value=100).
        DEBIT (int): Amount/coins deducted from wallet (value=200).
    """

    CREDIT = 100
    DEBIT = 200


class WalletTransactionSourceType(Enum):
    """
    Source type for wallet transactions.

    Attributes:
        COIN (int): Transaction related to coins (value=100).
        AMOUNT (int): Transaction related to currency amount (value=200).
    """

    COIN = 100
    AMOUNT = 200


class WalletTransactionReferenceType(Enum):
    """
    Reference type for wallet transactions.

    Attributes:
        CALL (int): Transaction for call charge (value=100).
        RECHARGE (int): Transaction for coin recharge (value=200).
        PAYOUT (int): Transaction for payout (value=300).
        ORDER (int): Transaction for order payment (value=400).
        EARNING (int): Transaction for earning credit (value=500).
        REFUND (int): Transaction for refund credit (value=600).
        REVERSAL (int): Transaction for reversal of previous transaction (value=900).
        CHARGES (int): Transaction for charges deduction (value=700).
    """

    CALL = 100  # Coin charged for a call
    RECHARGE = 200  # Coins added via recharge
    PAYOUT = 300  # Transaction for payout
    ORDER = 400  # Payment for an order
    EARNING = 500  # Earning credited to wallet
    REFUND = 600  # Refund credited to wallet
    REVERSAL = 900  # Reversal of a previous transaction
    CHARGES = 700  # Charges deducted from wallet


class WalletTransaction(SoftDeletedEntity, AuditableEntity):
    """Wallet transaction record with amounts, coins, and reference tracking."""

    __collection__ = "wallettransactions"

    wallet_id: UniqueId = Field(..., description="Associated wallet identifier.")
    user_id: UniqueId = Field(..., description="User who owns this transaction.")
    type_id: int = Field(
        ...,
        description="Transaction type (CREDIT or DEBIT).",
    )
    source_type_id: int = Field(
        ...,
        description="Source type (COIN or AMOUNT).",
    )
    amount: Optional[int] = Field(
        default=None, description="Amount affected in smallest currency unit."
    )
    balance_after: Optional[int] = Field(
        default=None, description="Balance after transaction in smallest currency unit."
    )
    coins: Optional[int] = Field(default=None, description="Coins affected.")
    coin_balance_after: Optional[int] = Field(
        default=None, description="Coin balance after transaction."
    )
    reference_type_id: int = Field(
        ..., description="Reference type (CALL, RECHARGE, PAYOUT, ORDER, EARNING)."
    )
    reference_ids: List[UniqueId] = Field(
        default_factory=list,
        description="Related reference IDs (CallLogId, OrderId, etc).",
    )
    coin_exchange_rate: Optional[int] = Field(
        default=None, description="Coin-to-currency exchange rate if applicable."
    )
    related_transaction_id: Optional[UniqueId] = Field(
        default=None,
        description="Related transaction for reversals or adjustments.",
    )
    comment: Optional[str] = Field(
        default=None, description="Additional notes or comments about the transaction."
    )

    @property
    def type(self) -> WalletTransactionType:
        """Returns the transaction type as an enum."""
        return WalletTransactionType(self.type_id)

    @type.setter
    def type(self, _type: WalletTransactionType):
        self.type_id = _type.value

    @property
    def source_type(self) -> WalletTransactionSourceType:
        """Returns the source type as an enum."""
        return WalletTransactionSourceType(self.source_type_id)

    @source_type.setter
    def source_type(self, _source_type: WalletTransactionSourceType):
        self.source_type_id = _source_type.value

    @property
    def reference_type(self) -> WalletTransactionReferenceType:
        """Returns the reference type as an enum."""
        return WalletTransactionReferenceType(self.reference_type_id)

    @reference_type.setter
    def reference_type(self, _reference_type: WalletTransactionReferenceType):
        self.reference_type_id = _reference_type.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for WalletTransaction model."""

        WALLET_ID = "WalletId"
        USER_ID = "UserId"
        TYPE_ID = "TypeId"
        SOURCE_TYPE_ID = "SourceTypeId"
        AMOUNT = "Amount"
        BALANCE_AFTER = "BalanceAfter"
        COINS = "Coins"
        COIN_BALANCE_AFTER = "CoinBalanceAfter"
        REFERENCE_TYPE_ID = "ReferenceTypeId"
        REFERENCE_IDS = "ReferenceIds"
        COIN_EXCHANGE_RATE = "CoinExchangeRate"
        RELATED_TRANSACTION_ID = "RelatedTransactionId"
        COMMENT = "Comment"


class WalletHoldStatus(Enum):
    """
    Status of a wallet hold.

    Attributes:
        CREATED (int): Hold placed (value=100).
        CAPTURED (int): Charged successfully (value=200).
        RELEASED (int): Released back to wallet (value=300).
        EXPIRED (int): Auto-expired (value=400).
    """

    CREATED = 100  # Hold placed
    CAPTURED = 200  # Charged successfully
    RELEASED = 300  # Released back to wallet
    EXPIRED = 400  # Auto-expired


class WalletHold(SoftDeletedEntity, AuditableEntity):
    """Reserved wallet balance or coins for future charge."""

    __collection__ = "walletholds"

    wallet_id: UniqueId = Field(..., description="Associated wallet identifier.")
    user_id: UniqueId = Field(..., description="Wallet owner.")
    amount_on_hold: Optional[int] = Field(
        default=None, description="Amount reserved in smallest currency unit."
    )
    coins_on_hold: Optional[int] = Field(default=None, description="Coins reserved.")
    status_id: int = Field(
        default=WalletHoldStatus.CREATED.value, description="Current hold status."
    )
    reference_type_id: int = Field(
        ..., description="Reference type (CALL, ORDER, PAYOUT, etc)."
    )
    reference_ids: List[UniqueId] = Field(
        default_factory=list, description="Related reference identifiers."
    )
    expires_at: Optional[int] = Field(
        default=None, description="Epoch timestamp when hold expires automatically."
    )
    transaction_id: Optional[UniqueId] = Field(
        default=None,
        description="Transaction ID if hold has been captured or released.",
    )
    comment: Optional[str] = Field(
        default=None, description="Notes or reason for hold."
    )

    @property
    def status(self) -> WalletHoldStatus:
        """Returns the status of the wallet hold as an enum."""
        return WalletHoldStatus(self.status_id)

    @status.setter
    def status(self, value: WalletHoldStatus):
        """Sets the status of the wallet hold."""
        self.status_id = value.value

    @property
    def reference_type(self) -> WalletTransactionReferenceType:
        """Returns the reference type as an enum."""
        return WalletTransactionReferenceType(self.reference_type_id)

    @reference_type.setter
    def reference_type(self, _reference_type: WalletTransactionReferenceType):
        self.reference_type_id = _reference_type.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for WalletHold model."""

        WALLET_ID = "WalletId"
        USER_ID = "UserId"
        AMOUNT_ON_HOLD = "AmountOnHold"
        COINS_ON_HOLD = "CoinsOnHold"
        STATUS_ID = "StatusId"
        REFERENCE_TYPE_ID = "ReferenceTypeId"
        REFERENCE_IDS = "ReferenceIds"
        EXPIRES_AT = "ExpiresAt"
        TRANSACTION_ID = "TransactionId"
        COMMENT = "Comment"
