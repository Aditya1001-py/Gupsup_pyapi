from datetime import datetime
from typing import List, Optional
from pydantic import Field
from enum import Enum

from ...core.base import UniqueId
from ...schemas.enums import AlertType
from .base import SoftDeletedEntity, AuditableEntity, EntityBaseModel


class ExpertOnboardingStage(Enum):
    """
    Expert onboarding stage definitions.

    Attributes:
        VERIFICATION (int): Expert is under verification review (value=100).
        COMPLETED (int): Expert has successfully completed onboarding (value=200).
        REJECTED (int): Expert onboarding application was rejected (value=300).
        BANNED (int): Expert is banned from the platform (value=400).
    """

    VERIFICATION = 100
    COMPLETED = 200
    REJECTED = 300
    BANNED = 400


class ExpertBadge(Enum):
    """
    Expert performance badge definitions.

    Attributes:
        STAR (int): Standard or entry-level expert badge (value=100).
        GOLD (int): High-performing expert badge (value=200).
        DIAMOND (int): Top-tier expert badge for exceptional performance (value=300).
    """

    STAR = 100
    GOLD = 200
    DIAMOND = 300


class BlockedDetail(EntityBaseModel):
    """Blocked detail information."""

    initialized_at: datetime = Field(
        ...,
        description="Timestamp when the expert was blocked.",
    )
    released_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the block was lifted. Null indicates a permanent block.",
    )
    reasons: Optional[List[str]] = Field(
        default=None,
        description="List of reasons explaining why the expert was blocked.",
    )
    applied_by: UniqueId = Field(
        ...,
        description="ID of the admin or system user who applied the block.",
    )

    class F:
        """Database field names for BlockedDetail model."""

        INITIALIZED_AT = "InitializedAt"
        RELEASED_AT = "ReleasedAt"
        REASONS = "Reasons"
        APPLIED_BY = "AppliedBy"


class CallStats(EntityBaseModel):
    """Call statistics."""

    incoming_count: int = Field(
        ..., description="Total number of incoming calls received by the expert."
    )
    outgoing_count: int = Field(
        ..., description="Total number of outgoing calls made by the expert."
    )
    missed_count: int = Field(
        ..., description="Total number of calls missed by the expert."
    )
    total_incoming_seconds: int = Field(
        ..., description="Total duration of all incoming calls in seconds."
    )
    total_outgoing_seconds: int = Field(
        ..., description="Total duration of all outgoing calls in seconds."
    )

    class F:
        """Database field names for CallStats model."""

        INCOMING_COUNT = "IncomingCount"
        OUTGOING_COUNT = "OutgoingCount"
        MISSED_COUNT = "MissedCount"
        TOTAL_INCOMING_SECONDS = "TotalIncomingSeconds"
        TOTAL_OUTGOING_SECONDS = "TotalOutgoingSeconds"


class SystemMessage(EntityBaseModel):
    """System message."""

    id: UniqueId = Field(..., description="Unique identifier for the system message.")
    message: str = Field(..., description="Content of the system-generated message.")
    type_id: int = Field(
        ...,
        description="Numeric type identifier for the alert type (error, warning, info, success).",
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the system message was created."
    )

    @property
    def type(self) -> AlertType:
        """Get alert type enum."""
        return AlertType(self.type_id)

    @type.setter
    def type(self, value: AlertType) -> None:
        """Set alert type enum."""
        self.type_id = value.value

    class F:
        """Database field names for SystemMessage model."""

        ID = "Id"
        MESSAGE = "Message"
        TYPE_ID = "TypeId"
        CREATED_AT = "CreatedAt"


class Expert(SoftDeletedEntity, AuditableEntity):
    """Database model for an expert profile."""

    __collection__ = "experts"

    user_id: UniqueId = Field(
        ..., description="ID of the user associated with this expert profile."
    )
    wallet_id: UniqueId = Field(
        ...,
        description="ID of the wallet linked to this expert for financial transactions.",
    )
    language_ids: Optional[List[UniqueId]] = Field(
        ..., description="List of language IDs that the expert can communicate in."
    )
    onboarding_stage_id: int = Field(
        default=ExpertOnboardingStage.VERIFICATION.value,
        description="Current stage in the expert onboarding process (VERIFICATION, COMPLETED, REJECTED, BANNED).",
    )
    onboarding_rejection_count: int = Field(
        default=0,
        description="Number of times the expert's onboarding application has been rejected.",
    )
    introduction: Optional[str] = Field(
        default=None,
        description="Expert's self-introduction or bio text displayed to users.",
    )
    is_verified: bool = Field(
        default=False,
        description="Indicates whether the expert has been verified by the system.",
    )
    verified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the expert was verified. Only set if is_verified is true.",
    )
    is_blocked: bool = Field(
        default=False,
        description="Indicates whether the expert is currently blocked from the platform.",
    )
    blocked_detail: Optional[BlockedDetail] = Field(
        default=None,
        description="Detailed information about the block, including reasons and timeline.",
    )
    badge_id: Optional[int] = Field(
        default=None,
        description="Numeric identifier for the expert's performance badge (STAR, GOLD, DIAMOND).",
    )
    has_custom_call_rate: bool = Field(
        default=False,
        description="Indicates whether this expert has a custom call rate that overrides the default.",
    )
    call_rate_per_minute: Optional[int] = Field(
        default=None,
        ge=0,
        description="Custom call rate charged per minute in coins. Only applicable if has_custom_call_rate is true.",
    )
    has_custom_earning_rate: bool = Field(
        default=False,
        description="Indicates whether this expert has a custom earning rate that overrides the default.",
    )
    earning_rate_per_minute: Optional[int] = Field(
        default=None,
        ge=0,
        description="Custom earning rate per minute in coins. Only applicable if has_custom_earning_rate is true.",
    )
    minimum_call_balance_seconds: Optional[int] = Field(
        default=120,
        description="Minimum call balance required in seconds before the expert can initiate or accept calls.",
    )
    outgoing_seconds_limit: Optional[int] = Field(
        default=None,
        description="Maximum allowed duration for outgoing calls in seconds.",
    )
    is_online: bool = Field(
        default=False,
        description="Indicates whether the expert is currently online and available.",
    )
    is_busy_on_call: bool = Field(
        default=False,
        description="Indicates whether the expert is currently engaged in a call.",
    )
    last_seen_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the expert was last seen online or active.",
    )
    call_stats: CallStats = Field(
        default_factory=CallStats,
        description="Aggregated statistics of the expert's call activity.",
    )
    sample_voice_url: Optional[str] = Field(
        default=None,
        description="URL of the expert's sample voice recording for user preview.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the expert profile is active and visible on the platform.",
    )
    average_rating: Optional[float] = Field(
        default=None,
        description="Average rating score calculated from user reviews.",
    )
    rating_count: int = Field(
        default=0,
        description="Total number of ratings received by the expert.",
    )
    system_messages: Optional[List[SystemMessage]] = Field(
        default_factory=list,
        description="List of system-generated messages or notifications for the expert.",
    )

    @property
    def onboarding_stage(self) -> ExpertOnboardingStage:
        """Get onboarding stage enum."""
        return ExpertOnboardingStage(self.onboarding_stage_id)

    @onboarding_stage.setter
    def onboarding_stage(self, value: ExpertOnboardingStage) -> None:
        """Set onboarding stage enum."""
        self.onboarding_stage_id = value.value

    @property
    def badge(self) -> Optional[ExpertBadge]:
        """Get badge enum."""
        return ExpertBadge(self.badge_id) if self.badge_id else None

    @badge.setter
    def badge(self, value: Optional[ExpertBadge]) -> None:
        """Set badge enum."""
        self.badge_id = value.value if value else None

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Expert model."""

        USER_ID = "UserId"
        WALLET_ID = "WalletId"
        LANGUAGE_IDS = "LanguageIds"
        ONBOARDING_STAGE_ID = "OnboardingStageId"
        ONBOARDING_REJECTION_COUNT = "OnboardingRejectionCount"
        INTRODUCTION = "Introduction"
        IS_VERIFIED = "IsVerified"
        VERIFIED_AT = "VerifiedAt"
        IS_BLOCKED = "IsBlocked"
        BLOCKED_DETAIL = "BlockedDetail"
        BADGE_ID = "BadgeId"
        HAS_CUSTOM_CALL_RATE = "HasCustomCallRate"
        CALL_RATE_PER_MINUTE = "CallRatePerMinute"
        HAS_CUSTOM_EARNING_RATE = "HasCustomEarningRate"
        EARNING_RATE_PER_MINUTE = "EarningRatePerMinute"
        MINIMUM_CALL_BALANCE_SECONDS = "MinimumCallBalanceSeconds"
        OUTGOING_SECONDS_LIMIT = "OutgoingSecondsLimit"
        IS_ONLINE = "IsOnline"
        IS_BUSY_ON_CALL = "IsBusyOnCall"
        LAST_SEEN_AT = "LastSeenAt"
        CALL_STATS = "CallStats"
        SAMPLE_VOICE_URL = "SampleVoiceUrl"
        IS_ACTIVE = "IsActive"
        AVERAGE_RATING = "AverageRating"
        RATING_COUNT = "RatingCount"
        SYSTEM_MESSAGES = "SystemMessages"
