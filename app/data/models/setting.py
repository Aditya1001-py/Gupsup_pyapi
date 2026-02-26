from typing import Optional
from pydantic import Field
from ...schemas.enums import Platform
from .base import SoftDeletedEntity, AuditableEntity


class Setting(SoftDeletedEntity, AuditableEntity):
    """Model representing an application configuration setting."""

    __collection__ = "settings"

    key: str = Field(
        ...,
        description="Unique identifier for the configuration key (e.g., 'max_upload_size').",
    )
    value: str = Field(
        ...,
        description="Value of the configuration key (stored as string for flexibility).",
    )
    group: Optional[str] = Field(
        default=None,
        description="Optional group name or category to logically organize settings.",
    )
    platform_id: int = Field(
        default=Platform.COMMON.value,
        description="Platform ID for which this setting applies (stored as enum value).",
    )
    is_read_only: bool = Field(
        default=False,
        description="If True, prevents modification of the configuration value.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the configuration is active and usable by the system.",
    )

    @property
    def platform(self) -> Platform:
        """Get the Platform enum from platform_id."""
        return Platform(self.platform_id)

    @platform.setter
    def platform(self, value: Platform) -> None:
        """Set the platform using Platform enum."""
        self.platform_id = value.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Setting model."""

        KEY = "Key"
        VALUE = "Value"
        GROUP = "Group"
        PLATFORM_ID = "PlatformId"
        IS_READ_ONLY = "IsReadOnly"
        IS_ACTIVE = "IsActive"

    class Keys:
        TERMS_CONDITIONS_URL = "TermsConditionsLink"
        PRIVACY_POLICY_URL = "PrivacyPolicyLink"
        REFUND_POLICY_URL = "RefundPolicyLink"
        ABOUT_US_URL = "AboutUsLink"
        APP_SHARE_TEXT = "AppShareText"
        APP_SHARE_IMAGE_URL = "AppShareImageLink"
        EXPERT_RATING_SYNCED_AT = "ExpertRatingSyncedAt"
        USER_RATING_SYNCED_AT = "UserRatingSyncedAt"

        class OAuth:
            _GROUP = "OAuth"
            PHONE_LOGIN_ENABLED = "PhoneLoginEnabled"
            PHONE_OTP_LENGTH = "PhoneOtpLength"
            PHONE_OTP_RESEND_LIMIT = "PhoneOtpResendLimit"
            PHONE_OTP_RESEND_INTERVAL = "PhoneOtpResendInterval"
            PHONE_OTP_EXPIRY_MINUTES = "PhoneOtpExpiryMinutes"
            GOOGLE_LOGIN_ENABLED = "GoogleLoginEnabled"

        class GoogleOAuth:
            _GROUP = "GoogleOAuth"
            CLIENT_ID = "ClientId"
            REQUEST_SCOPE = "RequestScope"

        class PrimiumPurchase:
            _GROUP = "PremiumPurchase"
            ENABLED = "Enabled"
            PRODUCT_ID = "ProductId"
            TRAIL_CONFIRM_DIALOG_ENABLED = "TrialConfirmDialogEnabled"

        class AppUpdateDialog:
            _GROUP = "AppUpdateDialog"
            ENABLED = "Enabled"
            MESSAGE_TEXT = "MessageText"
            UPDATE_URL = "UpdateUrl"
            MINIMUM_VERSION = "MinimumVersion"
