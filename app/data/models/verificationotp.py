from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import Field
from datetime import datetime
from ...core.utils import datetime_now
from ...core.constants import OTP_RESEND_LIMIT
from .base import SoftDeletedEntity, RemoteEnvironment
from ...core.base import UniqueId


class OtpPurpose(Enum):
    """
    Enum for OTP purposes, each represented by a specific integer value.

    Attributes:
        AUTH (int): Used for user authentication or login (value 100).
        RESET (int): Used for password or account reset (value 101).
        VERIFY (int): Used for verifying email or phone number (value 103).
    """

    AUTH = 100  # Used for user authentication/login
    RESET = 101  # Used for password or credential reset
    VERIFY = 103  # Used for verifying contact info (email/phone)


class OtpType(Enum):
    """
    Enum for OTP delivery types, each represented by a specific integer value.

    Attributes:
        PHONE (int): OTP sent via SMS or phone call (value 100).
        EMAIL (int): OTP sent to an email address (value 101).
    """

    PHONE = 100  # OTP sent via SMS or call to a phone number
    EMAIL = 101  # OTP sent via email


class VerificationOtp(SoftDeletedEntity):
    """Model representing an OTP verification record with metadata and usage tracking."""

    __collection__ = "verificationotps"

    otp: str = Field(..., description="One-time password string sent to the user.")
    type_id: int = Field(
        default=OtpType.PHONE.value,
        description="Type of OTP delivery (e.g., PHONE, EMAIL).",
    )
    user_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique identifier of the user this OTP is associated with.",
    )
    login_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique identifier referencing the UserLogin record associated with this OTP.",
    )
    purpose_id: int = Field(
        default=OtpPurpose.AUTH.value,
        description="Purpose for which the OTP is being used.",
    )
    expired_at: datetime = Field(..., description="Datetime when the OTP expires.")
    dialcode: Optional[str] = Field(
        default=None, description="Dial code used with phone number (e.g., '+91')."
    )
    phone_number: Optional[str] = Field(
        default=None, description="User's phone number if OTP is phone-based."
    )
    email_id: Optional[str] = Field(
        default=None, description="User's email address if OTP is email-based."
    )
    request_environment: RemoteEnvironment = Field(
        ..., description="Client environment data where the OTP was requested."
    )
    resend_limit: int = Field(
        default=OTP_RESEND_LIMIT,
        description="Maximum allowed resend attempts for the OTP.",
    )
    resend_count: Optional[int] = Field(
        default=0, description="Current resend count for the OTP."
    )
    verify_attempts: Optional[int] = Field(
        default=0, description="Total verification attempts made."
    )
    verified_at: Optional[datetime] = Field(
        default=None, description="Datetime when the OTP was verified."
    )
    verify_environment: Optional[RemoteEnvironment] = Field(
        default=None, description="Client environment from which OTP was verified."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional metadata or context-specific information related to the object.",
    )
    otp_send_success: bool = Field(
        default=False, description="Indicates whether the OTP was successfully sent."
    )
    otp_send_logs: Optional[List[str]] = Field(
        default=None, description="Logs or messages related to the OTP send operation."
    )
    otp_send_reference_id: Optional[str] = Field(
        default=None, description="Reference ID returned when sending the OTP."
    )
    created_at: datetime = Field(
        default_factory=datetime_now, description="Timestamp of OTP creation."
    )
    created_by: str = Field(..., description="User or system who generated the OTP.")
    modified_at: Optional[datetime] = Field(
        default=None, description="Datetime of last OTP modification."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User or system who last modified the OTP."
    )

    @property
    def is_banned(self) -> bool:
        """True if verification attempts exceeded the allowed limit (>= 6)."""
        return (self.verify_attempts or 0) >= 6

    @property
    def is_verified(self) -> bool:
        """True if OTP has been verified successfully."""
        return self.verified_at is not None and self.verified_at != datetime.min

    @property
    def type(self) -> OtpType:
        """Returns the OTP delivery type as an enum."""
        return OtpType(self.type_id)

    @type.setter
    def type(self, _type: OtpType):
        """Sets the OTP type using an enum."""
        self.type_id = _type.value

    @property
    def purpose(self) -> OtpPurpose:
        """Returns the OTP purpose as an enum."""
        return OtpPurpose(self.purpose_id)

    @purpose.setter
    def purpose(self, _purpose: OtpPurpose):
        """Sets the OTP purpose using an enum."""
        self.purpose_id = _purpose.value

    def get_provider_key(self, email: bool = False) -> str:
        """
        Generate a normalized key used for OTP lookup.

        Args:
            email (bool): If True, returns the email ID; otherwise returns dialcode + phone.

        Returns:
            str: The provider key.
        """
        if email:
            return self.email_id or ""
        dialcode = (self.dialcode or "").replace("+", "")
        return f"{dialcode}{self.phone_number or ''}"

    class F(SoftDeletedEntity.Fields):
        """Field constants for use in queries or indexes, matching attribute order and names."""

        OTP = "Otp"
        TYPE_ID = "TypeId"
        USER_ID = "UserId"
        LOGIN_ID = "LoginId"
        PURPOSE_ID = "PurposeId"
        EXPIRED_AT = "ExpiredAt"
        DIALCODE = "Dialcode"
        PHONE_NUMBER = "PhoneNumber"
        EMAIL_ID = "EmailId"
        REQUEST_ENVIRONMENT = "RequestEnvironment"
        RESEND_LIMIT = "ResendLimit"
        RESEND_COUNT = "ResendCount"
        VERIFY_ATTEMPTS = "VerifyAttempts"
        VERIFIED_AT = "VerifiedAt"
        VERIFY_ENVIRONMENT = "VerifyEnvironment"
        EXTRAS = "Extras"
        OTP_SEND_SUCCESS = "OtpSendSuccess"
        OTP_SEND_LOGS = "OtpSendLogs"
        OTP_SEND_REFERENCE_ID = "OtpSendReferenceId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
