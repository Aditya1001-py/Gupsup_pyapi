from dataclasses import dataclass, field
from dataclasses_json import LetterCase, dataclass_json
from pydantic import Field
from typing import List, Optional
from datetime import datetime, timezone
from .base import (
    SoftDeletedEntity,
    RemoteEnvironment,
    BaseExtendedAttribute,
    EntityBaseModel,
)
from ...schemas.enums import AuthProvider, PasswordFormat
from ...core.base import UniqueId

POSTER_TEMPLATE_DETAIL_SET = {"NAME", "DESIGNATION"}
POSTER_TEMPLATE_CONTACT_SET = {"PHONE", "EMAIL"}
POSTER_TEMPLATE_SOCIAL_SET = {"FACEBOOK", "YOUTUBE", "INSTAGRAM", "TWITTER"}


class User(SoftDeletedEntity):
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
    api_enabled: bool = Field(
        default=False, description="Indicates if API access is enabled for the user."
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
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the user was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this user."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the user was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified this user."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the user is currently active."
    )
    is_read_only: bool = Field(
        default=False, description="Indicates if the user is read-only."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Static fields representing field names in PascalCase for the User model."""

        USERNAME = "Username"
        FIRST_NAME = "FirstName"
        LAST_NAME = "LastName"
        DISPLAY_NAME = "DisplayName"
        DIALCODE = "Dialcode"
        PHONE_NUMBER = "PhoneNumber"
        EMAIL_ID = "EmailId"
        API_ENABLED = "ApiEnabled"
        TWO_FACTOR_ENABLED = "TwoFactorEnabled"
        LOCKOUT_END_AT = "LockoutEndAt"
        LOCKOUT_ENABLED = "LockoutEnabled"
        FORGOT_PASSWORD_ATTEMPTES = "ForgotPasswordAttempts"
        FORGOT_PASSWORD_LOCK_UNTIL = "ForgotPasswordLockUntil"
        FORGOT_PASSWORD_LOCKED = "ForgotPasswordLocked"
        ACCESS_FAILED_COUNT = "AccessFailedCount"
        SECURITY_STAMP = "SecurityStamp"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
        IS_READ_ONLY = "IsReadOnly"


class UserRole(SoftDeletedEntity):
    """Model representing a user-role claim, linking a user to a role in the system."""

    __collection__ = "userroles"

    user_id: UniqueId = Field(
        ..., description="Identifier of the user associated with the role."
    )
    role_id: UniqueId = Field(
        ..., description="Identifier of the role associated with the user."
    )
    is_read_only: bool = Field(
        default=False, description="Indicates if the user-role claim is read-only."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the user-role claim was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created the user-role claim."
    )
    modified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the user-role claim was last modified, if any.",
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified the user-role claim, if any.",
    )

    class Fields(SoftDeletedEntity.Fields):
        """Static fields representing field names in PascalCase for the UserRole model."""

        USER_ID = "UserId"
        ROLE_ID = "RoleId"
        IS_READ_ONLY = "IsReadOnly"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class UserClaim(SoftDeletedEntity):
    """Model representing an UserClaim."""

    __collection__ = "userclaims"

    user_id: UniqueId = Field(..., description="Entity identifier associated with the claim")
    claim_id: UniqueId = Field(..., description="Claim identifier")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the claim was created",
    )
    created_by: str = Field(..., description="Identifier for the creator of the claim")
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the claim was last modified, if any"
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier for the last modifier, if any"
    )

    class Fields(SoftDeletedEntity.Fields):
        USER_ID = "UserId"
        CLAIM_ID = "ClaimId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class UserLogin(SoftDeletedEntity):
    """Model representing a user's login information."""

    __collection__ = "userlogins"

    user_id: UniqueId = Field(
        ..., description="Entity identifier associated with the user login."
    )
    provider_id: int = Field(
        default=AuthProvider.DEFAULT.value,
        description="Authentication provider used for the login.",
    )
    provider_key: str = Field(
        ..., description="Unique key from the authentication provider for the user."
    )
    terms_ip: str = Field(
        ..., description="IP address of the user when they accepted the terms."
    )
    remote_environment: RemoteEnvironment = Field(
        default_factory=lambda: RemoteEnvironment(ip_address="0.0.0.0"),
        description="Environment details of the client associated with this login.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the login record was created.",
    )
    created_by: str = Field(
        ..., description="Identifier for the creator of the login record."
    )
    modified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the login record was last modified, if any.",
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier for the last modifier, if any."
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

    class Fields(SoftDeletedEntity.Fields):
        """Static fields representing field names in PascalCase for the UserLogin model."""

        USER_ID = "UserId"
        PROVIDER_ID = "ProviderId"
        PROVIDER_KEY = "ProviderKey"
        TERMS_IP = "TermsIp"
        REMOTE_ENVIRONMENT = "RemoteEnvironment"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class UserPassword(SoftDeletedEntity):
    """Model representing a user's password information."""

    __collection__ = "userpasswords"

    user_id: UniqueId = Field(
        ..., description="Identifier of the user associated with this password entry."
    )
    password: str = Field(
        ..., description="The stored password value (clear, hashed, or encrypted)."
    )
    password_format_id: int = Field(
        default=PasswordFormat.CLEAR,
        description="Numeric value representing the format used to store the password.",
    )
    password_salt: Optional[str] = Field(
        default=None, description="Optional salt used for hashing the password."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp indicating when the password was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user or system that created this record."
    )
    modified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp indicating the last modification time, if applicable.",
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user or system that last modified this record.",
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

    class F(SoftDeletedEntity.Fields):
        """Static fields representing field names in PascalCase for the UserPassword model."""

        USER_ID = "UserId"
        PASSWORD = "Password"
        PASSWORD_FORMAT_ID = "PasswordFormatId"
        PASSWORD_SALT = "PasswordSalt"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


class UserExtendedAttribute(BaseExtendedAttribute):

    __collection__ = "userextendedattributes"

    class Keys:
        IS_SIGNUP_COMPLETED = "IsSignupCompleted"
        SIGNUP_REFERRAL_CODE = "SigupReferralCode"
        IS_PRIMARY_PHONE_HAS_WHATSAPP = "IsPrimaryPhoneHasWhatsApp"
        IS_PRIMARY_EMAIL_VERIFIED = "IsPrimaryEmailVerified"
        DESIGNATION = "Designation"
        PROFILE_DP = "ProfileDp"
        ACTIVE_PROFILE_DP = "ActiveProfileDp"
        GREETING_TEMPLATE_CONFIG = "GreetingTemplateConfig"
        HAS_ACTIVE_PREMIUM_PLAN = "HasActivePremiumPlan"
        POSTER_CONTENT_EMAIL_ID = "PosterContentEmailId"
        POSTER_CONTENT_PHONE_NUMBER = "PosterContentPhoneNumber"
        MIXPANEL_INITIALIZED = "MixpanelInitialized"
        ACTIVE_LANGUAGE_ID = "ActiveLangaugeId"

        class SocialMedia:
            _GROUP = "SocialMedia"
            FACEBOOK = "Facebook"
            YOUTUBE = "YouTube"
            INSTAGRAM = "Instagram"
            TWITTER = "Twitter"


class UserPoliticalPartyTemplateConfig(EntityBaseModel):
    template_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the template, if any."
    )
    active_details: List[str] = Field(
        default_factory=list,
        description="List of active details associated with the user's political party.",
    )
    active_contacts: List[str] = Field(
        default_factory=list,
        description="List of active contact IDs for the user's political party.",
    )
    active_social_links: List[str] = Field(
        default_factory=list,
        description="List of active social media link IDs for the user's political party.",
    )

    class Fields(SoftDeletedEntity.Fields):
        """Static fields representing field names."""

        TEMPLATE_ID = "TemplateId"
        ACTIVE_DETAILS = "ActiveDetails"
        ACTIVE_CONTACTS = "ActiveContacts"
        ACTIVE_SOCIAL_LINKS = "ActiveSocialLinks"


class UserPoliticalParty(SoftDeletedEntity):

    __collection__ = "userparties"

    user_id: UniqueId = Field(..., description="Identifier for the user.")
    state_id: UniqueId = Field(..., description="Identifier for the state.")
    district_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the district, if any."
    )
    party_id: Optional[UniqueId] = Field(
        default=None, description="Identifier for the party, if any."
    )
    leader_ids: List[UniqueId] = Field(
        default_factory=list, description="List of leader IDs associated with the user."
    )
    template_configs: UserPoliticalPartyTemplateConfig = Field(
        default_factory=UserPoliticalPartyTemplateConfig,
        description="Configuration templates associated with the user's political party.",
    )
    is_primary: bool = Field(
        default=False,
        description="Indicates if this is the user's primary political party.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the record was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this record."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the record was last modified, if any."
    )
    modified_by: Optional[str] = Field(
        default=None,
        description="Identifier of the user who last modified this record, if any.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the record is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Static fields representing field names."""

        USER_ID = "UserId"
        STATE_ID = "StateId"
        DISTRICT_ID = "DistrictId"
        PARTY_ID = "PartyId"
        LEADER_IDS = "LeaderIds"
        TEMPLATE_CONFIGS = "TemplateConfigs"
        IS_PRIMARY = "IsPrimary"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class ProfileDpJsonModel:
    image_url: str
    is_bg_removed: bool = False
    bg_color: Optional[str] = None


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PosterTemplateConfigJsonModel:
    template_id: Optional[UniqueId]
    active_details: List[str] = field(default_factory=list)
    active_contacts: List[str] = field(default_factory=list)
    active_social_links: List[str] = field(default_factory=list)

