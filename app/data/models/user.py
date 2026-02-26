from enum import Enum
from pydantic import Field
from typing import Dict, List, Optional
from datetime import datetime

from .base import (
    BaseEntity,
    SoftDeletedEntity,
    RequestEnvironment,
    BaseExtendedAttribute,
    AuditableEntity,
    EntityBaseModel,
)
from ...schemas.enums import AuthProvider, Gender
from ...core.base import UniqueId
from ...core.utils import datetime_now


class User(SoftDeletedEntity, AuditableEntity):
    """Model representing a User with account, contact, and security information."""

    __collection__ = "users"

    username: str = Field(..., description="Username of the user.")
    first_name: str = Field(..., description="First name of the user.")
    last_name: Optional[str] = Field(default=None, description="Last name of the user.")
    display_name: str = Field(..., description="Display name for the user.")
    dialcode: Optional[str] = Field(
        default=None, description="Dialing code for the user's phone number."
    )
    phone_number: Optional[str] = Field(
        default=None, description="Phone number of the user."
    )
    email_id: Optional[str] = Field(default=None, description="Email ID of the user.")
    gender_id: Optional[int] = Field(
        default=None, description="Numeric value representing the user's gender."
    )
    two_factor_enabled: bool = Field(
        default=False, description="Indicates if two-factor authentication is enabled."
    )
    lockout_end_at: Optional[datetime] = Field(
        default=None, description="Timestamp when lockout ends, if user is locked out."
    )
    lockout_enabled: bool = Field(
        default=False, description="Indicates if lockout is enabled for the user."
    )
    access_failed_count: int = Field(
        default=0, description="Number of consecutive failed login attempts."
    )
    forgot_password_attempts: Optional[int] = Field(
        default=None, description="Number of consecutive 'Forgot Password' attempts."
    )
    forgot_password_lock_until: Optional[datetime] = Field(
        default=None,
        description="Time until which the user is locked out from using 'Forgot Password'.",
    )
    forgot_password_locked: Optional[bool] = Field(
        default=None,
        description="True if the user is currently locked out from 'Forgot Password'.",
    )
    security_stamp: str = Field(
        ..., description="Security stamp for tracking security changes."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the user is currently active."
    )
    is_read_only: bool = Field(
        default=False, description="Indicates if the user is read-only."
    )

    @property
    def gender(self) -> Optional[Gender]:
        """Returns the gender as a Gender enum, if set."""
        if self.gender_id is not None:
            return Gender(self.gender_id)
        return None

    @gender.setter
    def gender(self, _gender: Optional[Gender] = None):
        """Sets the gender using a Gender enum."""
        self.gender_id = _gender.value if _gender is not None else None

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for User model."""

        USERNAME = "Username"
        FIRST_NAME = "FirstName"
        LAST_NAME = "LastName"
        DISPLAY_NAME = "DisplayName"
        DIALCODE = "Dialcode"
        PHONE_NUMBER = "PhoneNumber"
        EMAIL_ID = "EmailId"
        GENDER_ID = "GenderId"
        TWO_FACTOR_ENABLED = "TwoFactorEnabled"
        LOCKOUT_END_AT = "LockoutEndAt"
        LOCKOUT_ENABLED = "LockoutEnabled"
        ACCESS_FAILED_COUNT = "AccessFailedCount"
        FORGOT_PASSWORD_ATTEMPTS = "ForgotPasswordAttempts"
        FORGOT_PASSWORD_LOCK_UNTIL = "ForgotPasswordLockUntil"
        FORGOT_PASSWORD_LOCKED = "ForgotPasswordLocked"
        SECURITY_STAMP = "SecurityStamp"
        IS_ACTIVE = "IsActive"
        IS_READ_ONLY = "IsReadOnly"


class UserRole(SoftDeletedEntity, AuditableEntity):
    """Model representing a user-role claim, linking a user to a role in the system."""

    __collection__ = "userroles"

    user_id: UniqueId = Field(
        ..., description="ObjectId of the user associated with the role."
    )
    role_id: UniqueId = Field(
        ..., description="ObjectId of the role associated with the user."
    )
    is_read_only: bool = Field(
        default=False, description="Indicates if the user-role claim is read-only."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for UserRole model."""

        USER_ID = "UserId"
        ROLE_ID = "RoleId"
        IS_READ_ONLY = "IsReadOnly"


class UserClaim(SoftDeletedEntity, AuditableEntity):
    """Model representing an UserClaim."""

    __collection__ = "userclaims"

    user_id: UniqueId = Field(
        ..., description="ObjectId of the user associated with the claim."
    )
    claim_id: UniqueId = Field(..., description="ObjectId of the claim.")

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for UserClaim model."""

        USER_ID = "UserId"
        CLAIM_ID = "ClaimId"


class UserLogin(SoftDeletedEntity, AuditableEntity):
    """Model representing a user's login information."""

    __collection__ = "userlogins"

    user_id: UniqueId = Field(
        ..., description="ObjectId of the user associated with the login."
    )
    provider_id: int = Field(
        default=AuthProvider.DEFAULT.value,
        description="Authentication provider used for the login.",
    )
    provider_key: str = Field(
        ..., description="Unique key from the authentication provider for the user."
    )
    external_id: Optional[str] = Field(
        default=None, description="External identifier from the auth provider."
    )
    terms_ip: str = Field(
        ..., description="IP address of the user when they accepted the terms."
    )
    request_environment: RequestEnvironment = Field(
        default_factory=lambda: RequestEnvironment(ip_address="0.0.0.0"),
        description="Environment details of the client associated with this login.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the login is currently active."
    )

    @property
    def provider(self) -> AuthProvider:
        return AuthProvider(self.provider_id)

    @provider.setter
    def provider(self, _provider: AuthProvider):
        self.provider_id = _provider.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for UserLogin model."""

        USER_ID = "UserId"
        PROVIDER_ID = "ProviderId"
        PROVIDER_KEY = "ProviderKey"
        EXTERNAL_ID = "ExternalId"
        TERMS_IP = "TermsIp"
        REQUEST_ENVIRONMENT = "RequestEnvironment"
        IS_ACTIVE = "IsActive"


class PasswordFormat(Enum):
    """
    Enum representing the format in which a password is stored.

    Attributes:
        CLEAR (int): Plain text password (value 100).
        HASHED (int): Password stored as a secure hash (value 200).
        ENCRYPTED (int): Password stored in encrypted form (value 201).
    """

    CLEAR = 100
    HASHED = 200
    ENCRYPTED = 201


class UserPassword(SoftDeletedEntity, AuditableEntity):
    """Model representing a user's password information."""

    __collection__ = "userpasswords"

    user_id: UniqueId = Field(
        ..., description="ObjectId of the user associated with this password entry."
    )
    password: str = Field(
        ..., description="The stored password value (clear, hashed, or encrypted)."
    )
    password_format_id: int = Field(
        default=PasswordFormat.CLEAR.value,
        description="Numeric value representing the format used to store the password.",
    )
    password_salt: Optional[str] = Field(
        default=None, description="Optional salt used for hashing the password."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the password is currently active."
    )

    @property
    def password_format(self) -> PasswordFormat:
        """
        Returns the password format as a PasswordFormat enum.
        """
        return PasswordFormat(self.password_format_id)

    @password_format.setter
    def password_format(self, _format: PasswordFormat):
        """
        Sets the password format using a PasswordFormat enum.
        """
        self.password_format_id = _format.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for UserPassword model."""

        USER_ID = "UserId"
        PASSWORD = "Password"
        PASSWORD_FORMAT_ID = "PasswordFormatId"
        PASSWORD_SALT = "PasswordSalt"
        IS_ACTIVE = "IsActive"


class UserSignupStage(Enum):
    """
    Enum representing different stages of user signup.

    Attributes:
        STARTED (int): Signup process started (value=100).
        GENDER_VERIFICATION (int): Gender verification stage (value=200).
        COMPLETED (int): Signup process completed (value=500).
    """

    STARTED = 100
    GENDER_VERIFICATION = 200
    COMPLETED = 500


class UserExtendedAttribute(BaseExtendedAttribute):

    __collection__ = "userextendedattributes"

    class Keys:
        SIGNUP_STAGE = "SignupStage"
        SIGNUP_REFERRAL_CODE = "SigupReferralCode"
        PRIMARY_PHONE_HAS_WHATSAPP = "IsPrimaryPhoneHasWhatsApp"
        PRIMARY_EMAIL_VERIFIED = "IsPrimaryEmailVerified"
        PROFILE_DP = "ProfileDp"
        LANGUAGE_ID = "LanguageId"
        ACTIVE_PROFILE_DP = "ActiveProfileDp"
        LAST_SEEN_AT = "LastSeenAt"
        AVERAGE_RATING = "AverageRating"
        RATING_COUNT = "RatingCount"

        class SignupCampaign:
            _GROUP = "SignupCampaign"
            SOURCE = "Source"
            MEDIUM = "Medium"
            CAMPAIGN = "Campaign"
            TERM = "Term"
            CONTENT = "Content"
            FBCLID = "FbClId"
            GCLID = "GClId"
            REFERRAL = "Referral"


class ProfileDp(EntityBaseModel):
    """Model for storing profile display picture information."""

    image_url: str = Field(
        ..., description="Public URL of the user's profile display picture."
    )
    is_custom: bool = Field(
        default=False,
        description="Indicates if the profile picture is a custom upload.",
    )
    avatar_id: Optional[str] = Field(
        default=None, description="Identifier for the avatar used, if applicable."
    )

    class F:
        """Database field names for ProfileDp model."""

        IMAGE_URL = "ImageUrl"
        IS_CUSTOM = "IsCustom"
        AVATAR_ID = "AvatarId"


class UserPresence(BaseEntity):
    """Represents an online user's realtime presence (TTL-based)."""

    __collection__ = "userpresences"

    user_id: UniqueId = Field(
        ...,
        description="Unique identifier of the user.",
    )
    is_busy: bool = Field(
        default=False,
        description="Indicates whether the user is currently busy.",
    )
    is_expert: bool = Field(
        default=False,
        description="Indicates whether the user is an expert.",
    )
    expert_id: Optional[UniqueId] = Field(
        default=None,
        description="Expert ID if the user is an expert.",
    )
    expert_is_online: Optional[bool] = Field(
        default=None,
        description="Indicates whether the expert is currently online.",
    )
    expert_average_rating: Optional[float] = Field(
        default=None,
        description="Average rating of the expert (read projection).",
    )
    expert_rating_count: Optional[int] = Field(
        default=None,
        description="Total rating count of the expert.",
    )
    expert_expertise_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of expertise IDs if the user is an expert.",
    )
    expert_language_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of language IDs if the user is an expert.",
    )
    call_log_id: Optional[UniqueId] = Field(
        default=None,
        description="Current call log ID if the user is on a call.",
    )
    user_tag_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of user tag IDs associated with the user.",
    )
    user_average_rating: Optional[float] = Field(
        default=None,
        description="Average rating of the user (read projection).",
    )
    user_rating_count: Optional[int] = Field(
        default=None,
        description="Total rating count of the user.",
    )
    user_language_id: Optional[UniqueId] = Field(
        default=None,
        description="Language ID of the user (read projection).",
    )
    created_at: datetime = Field(
        default_factory=datetime_now,
        description="Timestamp when the presence record was created.",
    )
    last_seen_at: datetime = Field(
        default_factory=datetime_now,
        description="Heartbeat timestamp; used by TTL index.",
    )
    conversation_id: Optional[UniqueId] = Field(
        default=None,
        description="Active conversation ID the user is engaged in.",
    )
    device_id: Optional[UniqueId] = Field(
        default=None,
        description="Identifier of the device associated with the presence.",
    )
    ip_address: Optional[str] = Field(
        default=None,
        description="IP address of the user device.",
    )
    device_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="List of device IDs associated with the user.",
    )
    ip_address_map: Optional[Dict[str, str]] = Field(
        default=None,
        description="Mapping of device IDs to their respective IP addresses.",
    )

    class F(BaseEntity.F):
        """Database field names for UserPresence."""

        USER_ID = "UserId"
        IS_BUSY = "IsBusy"
        IS_EXPERT = "IsExpert"
        EXPERT_ID = "ExpertId"
        EXPERT_IS_ONLINE = "ExpertIsOnline"
        EXPERT_AVERAGE_RATING = "ExpertAverageRating"
        EXPERT_RATING_COUNT = "ExpertRatingCount"
        EXPERT_EXPERTISE_IDS = "ExpertExpertiseIds"
        EXPERT_LANGUAGE_IDS = "ExpertLanguageIds"
        CALL_LOG_ID = "CallLogId"
        USER_TAG_IDS = "UserTagIds"
        USER_AVERAGE_RATING = "UserAverageRating"
        USER_RATING_COUNT = "UserRatingCount"
        USER_LANGUAGE_ID = "UserLanguageId"
        CREATED_AT = "CreatedAt"
        LAST_SEEN_AT = "LastSeenAt"
        CONVERSATION_ID = "ConversationId"
        DEVICE_ID = "DeviceId"
        IP_ADDRESS = "IpAddress"
        DEVICE_IDS = "DeviceIds"
        IP_ADDRESS_MAP = "IpAddressMap"
