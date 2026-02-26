from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from pydantic import Field

from ...core.base import UniqueId
from ...core.utils import datetime_now
from ...schemas.enums import Visibility
from .base import SoftDeletedEntity, AuditableEntity


class CallType(Enum):
    """
    Call type definitions.

    Attributes:
        VOICE (int): Voice call (value=100).
        VIDEO (int): Video call (value=200).
    """

    VOICE = 100
    VIDEO = 200


class CallDirection(Enum):
    """
    Call direction definitions.

    Attributes:
        USER_TO_EXPERT (int): Call from user to expert (value=100).
        EXPERT_TO_USER (int): Call from expert to user (value=200).
        USER_TO_USER (int): Call between users (value=300).
    """

    USER_TO_EXPERT = 100
    EXPERT_TO_USER = 200
    USER_TO_USER = 300


class CallStatus(Enum):
    """
    Call status definitions.

    Attributes:
        INITIATED (int): Call initiated (value=100).
        RINGING (int): Call is ringing (value=200).
        CONNECTED (int): Call connected successfully (value=300).
        ENDED (int): Call ended normally (value=400).
        FAILED (int): Call failed (value=500).
        CANCELLED (int): Call cancelled (value=600).
    """

    INITIATED = 100
    RINGING = 200
    CONNECTED = 300
    ENDED = 400
    FAILED = 500
    CANCELLED = 600


class CallProvider(Enum):
    """
    Call provider definitions.

    Attributes:
        INTERNAL (int): Internal call provider (value=100).
        ZEGOCLOUD (int): ZegoCloud third-party call provider (value=200).
    """

    INTERNAL = 100
    ZEGOCLOUD = 200


class CallLog(SoftDeletedEntity, AuditableEntity):
    """Call record between users with duration and charging details."""

    __collection__ = "calllogs"

    type_id: int = Field(
        default=CallType.VOICE.value,
        description="Type of the call (VOICE or VIDEO).",
    )
    direction_id: int = Field(
        default=CallDirection.USER_TO_EXPERT.value,
        description="Direction of the call between users.",
    )
    conversation_id: Optional[UniqueId] = Field(
        default=None, description="Associated conversation identifier."
    )
    caller_id: UniqueId = Field(..., description="User who initiated the call.")
    caller_ip_address: Optional[str] = Field(
        default=None, description="IP address of the caller."
    )
    caller_device_id: Optional[UniqueId] = Field(
        default=None, description="Device identifier of the caller."
    )
    recipient_id: UniqueId = Field(..., description="User who received the call.")
    recipient_ip_address: Optional[str] = Field(
        default=None, description="IP address of the recipient."
    )
    recipient_device_id: Optional[UniqueId] = Field(
        default=None, description="Device identifier of the recipient."
    )
    provider_id: int = Field(
        ...,
        description="Call service provider (INTERNAL, ZEGOCLOUD).",
    )
    external_id: Optional[str] = Field(
        default=None,
        description="External identifier from third-party call providers.",
    )
    start_at: datetime = Field(
        default_factory=datetime_now,
        description="Call start timestamp.",
    )
    end_at: Optional[datetime] = Field(
        default=None,
        description="Call end timestamp.",
    )
    duration_seconds: Optional[int] = Field(
        default=None,
        description="Total call duration in seconds.",
    )
    status_id: int = Field(
        default=CallStatus.INITIATED.value,
        description="Current status of the call.",
    )
    coin_charged: Optional[int] = Field(
        default=None,
        description="Total coins charged to caller.",
    )
    expert_earning: Optional[int] = Field(
        default=None,
        description="Total coins earned by expert.",
    )
    rate_per_minute: Optional[int] = Field(
        default=None,
        description="Call rate per minute in coins.",
    )
    chat_message_id: Optional[UniqueId] = Field(
        default=None, description="Associated chat message identifier for the call."
    )
    wallet_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the wallet used in the call."
    )
    wallet_hold_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the wallet hold during the call."
    )
    wallet_transaction_id: Optional[UniqueId] = Field(
        default=None,
        description="Identifier for the wallet transaction after the call.",
    )

    @property
    def type(self) -> CallType:
        """Returns the call type as an enum."""
        return CallType(self.type_id)

    @type.setter
    def type(self, _type: CallType):
        self.type_id = _type.value

    @property
    def direction(self) -> CallDirection:
        """Returns the call direction as an enum."""
        return CallDirection(self.direction_id)

    @direction.setter
    def direction(self, _direction: CallDirection):
        self.direction_id = _direction.value

    @property
    def status(self) -> CallStatus:
        """Returns the call status as an enum."""
        return CallStatus(self.status_id)

    @status.setter
    def status(self, _status: CallStatus):
        self.status_id = _status.value

    @property
    def provider(self) -> CallProvider:
        """Returns the call provider as an enum."""
        return CallProvider(self.provider_id)

    @provider.setter
    def provider(self, _provider: CallProvider):
        self.provider_id = _provider.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for CallLog model."""

        TYPE_ID = "TypeId"
        CONVERSATION_ID = "ConversationId"
        CALLER_ID = "CallerId"
        CALLER_IP_ADDRESS = "CallerIpAddress"
        CALLER_DEVICE_ID = "CallerDeviceId"
        RECIPIENT_ID = "RecipientId"
        RECIPIENT_IP_ADDRESS = "RecipientIpAddress"
        RECIPIENT_DEVICE_ID = "RecipientDeviceId"
        PROVIDER_ID = "ProviderId"
        EXTERNAL_ID = "ExternalId"
        START_AT = "StartAt"
        END_AT = "EndAt"
        DURATION_SECONDS = "DurationSeconds"
        STATUS_ID = "StatusId"
        COIN_CHARGED = "CoinCharged"
        EXPERT_EARNING = "ExpertEarning"
        RATE_PER_MINUTE = "RatePerMinute"
        CHAT_MESSAGE_ID = "ChatMessageId"
        WALLET_ID = "WalletId"
        WALLET_HOLD_ID = "WalletHoldId"
        WALLET_TRANSACTION_ID = "WalletTransactionId"


class CallLogEventType(Enum):
    """
    Call event type definitions.

    Attributes:
        INITIATED (int): Call initiated by caller (value=100).
        RINGING (int): Call ringing at recipient (value=101).
        CONNECTED (int): Call connected, charging begins (value=102).
        ENDED (int): Call ended normally (value=103).
        DROPPED (int): Call dropped due to connection loss (value=104).
        REJECTED (int): Call rejected by recipient (value=105).
        CANCELLED (int): Call cancelled by caller before answer (value=106).
        TIMEOUT (int): Recipient did not answer (timeout) (value=107).
        BUSY (int): Recipient was busy (value=108).
        FAILED (int): Call failed due to technical error (value=109).
        OFFLINE (int): Expert set status to offline (value=110).
        CHARGING_COMPLETED (int): Coins deducted from caller (value=200).
        CHARGING_FAILED (int): Coin deduction failed (value=201).
        CHARGE_LOG (int): Per-minute charge logged (value=202).
        INSUFFICIENT_BALANCE (int): Insufficient balance to initiate or continue call (value=203).
        EARNING_CREDITED (int): Earning credited to expert (value=300).
        EARNING_FAILED (int): Earning credit failed (value=301).
    """

    # Call Lifecycle Events (100+)
    INITIATED = 100
    RINGING = 101
    CONNECTED = 102
    ENDED = 103
    DROPPED = 104
    REJECTED = 105
    CANCELLED = 106
    TIMEOUT = 107
    BUSY = 108
    FAILED = 109
    OFFLINE = 110

    # Charging Events (200+)
    CHARGING_COMPLETED = 200
    CHARGING_FAILED = 201
    CHARGE_LOG = 202
    INSUFFICIENT_BALANCE = 203

    # Earning Events (300+)
    EARNING_CREDITED = 300
    EARNING_FAILED = 301


class CallLogEventSource(Enum):
    """
    Source of the call log event.

    Attributes:
        SYNC (int): Synchronized event from client/app (value=100).
        WEBHOOK (int): Event generated by external webhook (value=200).
        INTERNAL (int): Event generated internally by the application (value=300).
    """

    SYNC = 100
    WEBHOOK = 200
    INTERNAL = 300


class CallLogEvent(SoftDeletedEntity):
    """Event associated with a call log for tracking lifecycle, charging, and earning."""

    __collection__ = "calllogevents"

    type_id: int = Field(..., description="Event type from CallLogEventType.")
    source_id: int = Field(
        default=CallLogEventSource.SYNC.value,
        description="Source of the event (SYNC or WEBHOOK).",
    )
    call_log_id: UniqueId = Field(..., description="Associated call log identifier.")
    description: Optional[str] = Field(default=None, description="Event description.")
    visibility_id: int = Field(
        default=Visibility.PUBLIC.value,
        description="Event visibility (Internal, Public).",
    )
    metadata: Optional[Dict[str, Any]] = Field(
        default_factory=dict,
        description="Additional event metadata.",
    )
    created_at: datetime = Field(
        default_factory=datetime_now,
        description="Event creation timestamp.",
    )
    created_by: UniqueId = Field(..., description="User or system that created event.")

    @property
    def type(self) -> CallLogEventType:
        """Returns the event type as an enum."""
        return CallLogEventType(self.type_id)

    @type.setter
    def type(self, _type: CallLogEventType):
        self.type_id = _type.value

    @property
    def source(self) -> CallLogEventSource:
        """Returns the event source as an enum."""
        return CallLogEventSource(self.source_id)

    @source.setter
    def source(self, _source: CallLogEventSource):
        self.source_id = _source.value

    @property
    def visibility(self) -> Visibility:
        """Returns the visibility as an enum."""
        return Visibility(self.visibility_id)

    @visibility.setter
    def visibility(self, _visibility: Visibility):
        self.visibility_id = _visibility.value

    class F(SoftDeletedEntity.F):
        """Database field names for CallLogEvent model."""

        TYPE_ID = "TypeId"
        CALL_LOG_ID = "CallLogId"
        DESCRIPTION = "Description"
        VISIBILITY_ID = "VisibilityId"
        METADATA = "Metadata"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
