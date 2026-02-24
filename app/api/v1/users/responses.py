from datetime import datetime, timezone
from pydantic import Field
from typing import List, Optional
from ....schemas.responses import BaseResponse, LanguageModelResponse
from ....data.models.enrollment import EnrollmentStatus, EnrollmentMode, Enrollment
from ....data.models.subscription import SubscriptionStatus
from ....data.models.product import ProductType


class UserMePartyData(BaseResponse):
    """Represents the political party data of the user."""

    state_id: Optional[str] = Field(default=None, description="State identifier.")
    state_name: Optional[str] = Field(default=None, description="State Name.")
    district_id: Optional[str] = Field(default=None, description="District identifier.")
    district_name: Optional[str] = Field(default=None, description="District Name.")
    party_id: Optional[str] = Field(
        default=None, description="Political party identifier."
    )
    party_name: Optional[str] = Field(default=None, description="Political party Name.")
    leaders_ids: List[str] = Field(
        default_factory=list, description="List of leader IDs."
    )


class UserMeSocialLinks(BaseResponse):
    """Represents the social media links of the user."""

    facebook: Optional[str] = Field(default=None, description="Facebook profile URL.")
    youtube: Optional[str] = Field(default=None, description="YouTube channel URL.")
    instagram: Optional[str] = Field(default=None, description="Instagram profile URL.")
    twitter: Optional[str] = Field(default=None, description="Twitter profile URL.")


class UserMeTemplateConfig(BaseResponse):
    """Configuration for a user's selected template settings."""

    template_id: Optional[str] = Field(
        default=None, description="The unique identifier of the selected template."
    )
    active_details: List[str] = Field(
        default_factory=list,
        description="List of active detail fields selected by the user.",
    )
    active_contacts: List[str] = Field(
        default_factory=list,
        description="List of active contact fields selected by the user.",
    )
    active_social_links: List[str] = Field(
        default_factory=list,
        description="List of active social media links selected by the user.",
    )


class UserMeTemplateData(BaseResponse):
    """Represents the user's personalized template settings."""

    greetings: UserMeTemplateConfig = Field(
        default_factory=UserMeTemplateConfig,
        description="Configuration settings for greeting templates.",
    )
    political: UserMeTemplateConfig = Field(
        default_factory=UserMeTemplateConfig,
        description="Configuration settings for political templates.",
    )


class UserMePremiumDetail(BaseResponse):
    title: Optional[str] = Field(default=None, description="Plan name")
    enrollment_id: str = Field(..., description="Unique identifier for the enrollment.")
    subscription_id: Optional[str] = Field(
        default=None,
        description="Identifier of the associated subscription, if applicable.",
    )
    subscription_status: Optional[SubscriptionStatus] = Field(
        default=None, description="Current status of the associated subscription."
    )
    country_id: str = Field(
        ..., description="Identifier of the country associated with the enrollment."
    )
    product_type: ProductType = Field(
        ...,
        description="Type of the product associated with the enrollment (e.g., premium, basic).",
    )
    product_id: str = Field(
        ..., description="Unique identifier for the enrolled product."
    )
    started_at: datetime = Field(
        ..., description="Date and time when the enrollment started."
    )
    expired_at: Optional[datetime] = Field(
        default=None,
        description="Date and time when the enrollment expires, if applicable.",
    )
    mode: EnrollmentMode = Field(
        ..., description="Method of enrollment (e.g., backend, REST API)."
    )
    status: EnrollmentStatus = Field(
        ...,
        description="Current status of the enrollment (e.g., active, expired, pending).",
    )
    is_free: bool = Field(
        default=False, description="Indicates whether the enrollment is free."
    )
    created_at: datetime = Field(
        ..., description="Date and time when the record was created."
    )
    is_valid: bool = Field(
        default=False,
        description="Indicates whether the enrollment is currently valid.",
    )

    @classmethod
    def from_entity(cls, enrollment: Enrollment) -> "UserMePremiumDetail":
        instance = cls(
            title=enrollment.title,
            enrollment_id=enrollment.id,  # type: ignore
            subscription_id=enrollment.subscription_id,
            country_id=enrollment.country_id,
            product_type=enrollment.product_type,
            product_id=enrollment.product_id,
            started_at=enrollment.started_at,
            expired_at=enrollment.expired_at,
            mode=enrollment.mode,
            status=enrollment.status,
            created_at=enrollment.created_at,
        )

        # Handle buffer expiration
        dtnow = datetime.now(timezone.utc)
        if instance.expired_at and instance.expired_at < dtnow:
            instance.expired_at = enrollment.buffer_expired_at

        if instance.expired_at and instance.expired_at >= dtnow:
            instance.is_valid = True

        return instance


class UserMeResponse(BaseResponse):
    """User profile response including personal details, political affiliation, and social links."""

    id: str = Field(..., description="Unique identifier of the user.")
    display_name: str = Field(..., description="Full name displayed for the user.")
    first_name: str = Field(..., description="First name of the user.")
    last_name: Optional[str] = Field(
        default=None, description="Last name of the user, if available."
    )
    designation: Optional[str] = Field(
        default=None, description="Designation of the user, if available."
    )
    profile_dp: Optional[str] = Field(
        default=None, description="URL to the user's profile display picture."
    )
    profile_dp_id: Optional[str] = Field(
        default=None, description="ID of the user's profile display picture."
    )
    dialcode: Optional[str] = Field(
        default=None, description="Dialing code for the user's phone number."
    )
    phone_number: Optional[str] = Field(
        default=None, description="Phone number of the user."
    )
    is_whatsapp_active: Optional[bool] = Field(
        default=None, description="Indicates if the user's WhatsApp is active."
    )
    email_id: Optional[str] = Field(
        default=None, description="Email address of the user."
    )
    email_verified: Optional[bool] = Field(
        default=None, description="Indicates if the user's email is verified."
    )
    party_data: UserMePartyData = Field(
        default_factory=UserMePartyData,
        description="Political affiliations and party details of the user.",
    )
    social_links: UserMeSocialLinks = Field(
        default_factory=UserMeSocialLinks, description="Social media links of the user."
    )
    template_data: UserMeTemplateData = Field(
        default_factory=UserMeTemplateData,
        description="Poster template configurations of the user.",
    )
    has_premium_plan: bool = Field(
        default=False, description="Indicates if the user has an active premium plan."
    )
    premium_details: Optional[UserMePremiumDetail] = Field(
        default=None,
        description="Details about the user's premium plan, if subscribed.",
    )
    poster_phone_number: Optional[str] = Field(
        default=None, description="Contact phone number on the user's poster."
    )
    poster_email_id: Optional[str] = Field(
        default=None, description="Contact email address on the user's poster."
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the user account was created."
    )
    language: Optional[LanguageModelResponse] = Field(
        default=None,
        description="Language metadata associated with the resource, if available.",
    )


class UploadProfileDpResponse(BaseResponse):
    """Response model containing URLs and IDs for uploading  and processing a user's profile display picture (DP)."""

    upload_url: str = Field(..., description="URL for uploading the profile picture")
    upload_dp_id: str = Field(
        ..., description="Unique identifier for the uploaded profile picture."
    )
    removebg_url: Optional[str] = Field(
        default=None, description="URL for the processed image with background removed"
    )
    removebg_bgcolor: Optional[str] = Field(
        default=None,
        description="Background color used for the removed background image",
    )
    removebg_dp_id: Optional[str] = Field(
        default=None,
        description="Unique identifier for the processed image with background removed.",
    )
    removebg_error: Optional[str] = Field(
        default=None, description="Error message if background removal fails"
    )


class PaginatedProfielDpItem(BaseResponse):
    """Represents a single profile picture item."""

    id: str = Field(..., description="Unique identifier of the profile picture.")
    url: str = Field(..., description="URL to access the profile picture.")
    is_bg_removed: bool = Field(
        default=False, description="Indicates whether the background has been removed."
    )
    bg_color: Optional[str] = Field(
        default=None,
        description="Background color applied after background removal, if any.",
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the profile picture was created."
    )


class PaginatedPosterItem(BaseResponse):
    """Represents a single poster item."""

    id: str = Field(..., description="Unique identifier of the poster.")
    title: Optional[str] = Field(
        default=None, description="Title of the poster, if available."
    )
    thumbnail_url: str = Field(..., description="URL to the poster's thumbnail image.")
    created_at: datetime = Field(
        ..., description="Timestamp when the poster was created."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the poster was last modified."
    )


class ProfileImageBGRemoveResponse(BaseResponse):
    """Response model for a processed profile image after background removal."""

    id: Optional[str] = Field(
        default=None, description="Unique identifier of the processed profile image."
    )
    url: Optional[str] = Field(
        default=None, description="URL for the profile image with background removed."
    )
    bg_color: Optional[str] = Field(
        default=None, description="Background color applied after background removal."
    )
