from typing import Any, List, Optional
from pydantic import Field, field_validator
from ....schemas.commands import BaseCommand, ByIdCommand, BaseImageUploadCommand
from ....data.models.user import (
    POSTER_TEMPLATE_DETAIL_SET,
    POSTER_TEMPLATE_CONTACT_SET,
    POSTER_TEMPLATE_SOCIAL_SET,
)
from ....core.base import UniqueId


class SignupCommand(ByIdCommand):
    """Command for user signup."""

    dialcode: str = Field("+91", max_length=5, description="Country code.")
    phone_number: str = Field(..., max_length=12, description="User's phone number.")
    is_whatsapp_enabled: bool = Field(
        default=True, description="Indicates whatsapp enabled."
    )
    display_name: str = Field(..., max_length=60, description="Display name.")
    designation: Optional[str] = Field(
        default=None, max_length=100, description="User's designation (optional)."
    )
    referral_code: Optional[str] = Field(
        default=None, max_length=20, description="Referral code (optional)."
    )


class ChangeStateCommand(ByIdCommand):
    """Represents a command to update the current user's state selection."""

    state_id: UniqueId = Field(..., description="ID of the state.")


class ChangeDistrictCommand(ByIdCommand):
    """Represents a command to update the current user's district selection."""

    state_id: UniqueId = Field(..., description="ID of the state.")
    district_id: UniqueId = Field(..., description="ID of the district (optional).")


class ChangePartyCommand(ByIdCommand):
    """Represents a command to update the current user's party selection."""

    state_id: UniqueId = Field(..., description="ID of the state.")
    party_id: UniqueId = Field(..., description="ID of the party.")


class ChangeLeaderCommand(ByIdCommand):
    """Represents a command to update the user's party leader selection."""

    state_id: UniqueId = Field(..., description="The ID of the state.")
    party_id: UniqueId = Field(..., description="The ID of the party.")
    leader_ids: List[UniqueId] = Field(
        default_factory=list, description="List of leader IDs to be updated."
    )


class ChangeTemplateConfig(BaseCommand):
    """Represents a command to update template configurations."""

    template_id: UniqueId = Field(..., description="Template identifier.")
    active_details: List[str] = Field(
        default_factory=list, description="List of active detail identifiers."
    )
    active_contacts: List[str] = Field(
        default_factory=list, description="List of active contact identifiers."
    )
    active_social_links: List[str] = Field(
        default_factory=list, description="List of active social link identifiers."
    )

    @staticmethod
    def validate_list(obj, sets):
        invalid = set(obj) - sets
        if invalid:
            raise ValueError(
                f"Invalid Detail: {', '.join(invalid)}. Must be one of {', '.join(sets)}."
            )

    @field_validator("active_details")
    @classmethod
    def ensure_valid_details(cls, value: Any):
        ChangeTemplateConfig.validate_list(value, POSTER_TEMPLATE_DETAIL_SET)
        return value

    @field_validator("active_contacts")
    @classmethod
    def ensure_valid_contacts(cls, value: Any):
        ChangeTemplateConfig.validate_list(value, POSTER_TEMPLATE_CONTACT_SET)
        return value

    @field_validator("active_social_links")
    @classmethod
    def ensure_valid_social_links(cls, value: Any):
        ChangeTemplateConfig.validate_list(value, POSTER_TEMPLATE_SOCIAL_SET)
        return value


class ChangePoliticalTemplateConfig(ChangeTemplateConfig):
    """Command for updating political template configurations."""

    state_id: UniqueId = Field(..., description="State identifier.")
    party_id: UniqueId = Field(..., description="Party identifier.")


class ChangeTemplateCommand(ByIdCommand):
    """Command to handle template changes."""

    greetings: Optional[ChangeTemplateConfig] = Field(
        default=None, description="Greeting template configuration."
    )
    political: Optional[ChangePoliticalTemplateConfig] = Field(
        default=None, description="Political template configuration."
    )


class ModifySocialLinks(BaseCommand):
    """Represents modifications to social links for a user."""

    facebook: Optional[str] = Field(
        default=None, description="URL to the Facebook profile."
    )
    instagram: Optional[str] = Field(
        default=None, description="URL to the Instagram profile."
    )
    youtube: Optional[str] = Field(
        default=None, description="URL to the YouTube channel."
    )
    twitter: Optional[str] = Field(
        default=None, description="URL to the Twitter profile."
    )


class ModifyCommand(ByIdCommand):
    """
    Represents modifications to user attributes.
    Includes fields for personal details, contact information, and social links.
    """

    display_name: Optional[str] = Field(
        default=None, max_length=60, description="Updated display name for the user."
    )
    designation: Optional[str] = Field(
        default=None, max_length=100, description="Updated designation."
    )
    dialcode: Optional[str] = Field(
        default=None, max_length=5, description="Country dial code, e.g., '+1'."
    )
    phone_number: Optional[str] = Field(
        default=None, max_length=12, description="Updated phone number."
    )
    has_whatsapp: Optional[bool] = Field(
        default=None, description="Indicate phone has whastapp."
    )
    email_id: Optional[str] = Field(default=None, description="Updated email address.")
    primary_dp: Optional[UniqueId] = Field(
        default=None, description="Updated URL for the display picture."
    )
    social_links: Optional[ModifySocialLinks] = Field(
        default=None, description="Updated social media links."
    )
    poster_phone_number: Optional[str] = Field(
        default=None,
        max_length=15,
        description="Phone number displayed on the poster. Not used for profile or verification.",
    )
    poster_email_id: Optional[str] = Field(
        default=None,
        description="Email address displayed on the poster. Not used for profile or verification.",
    )


class UploadProfileDpCommand(BaseImageUploadCommand, ByIdCommand):
    """Represents the command for uploading and modifying the user's profile image."""

    remove_bg: bool = Field(
        default=False,
        description="A boolean flag to indicate if the background should be removed.",
    )


class RemoveProfileDpCommand(ByIdCommand):
    """Command to remove a profile display picture."""

    photo_id: UniqueId = Field(
        ..., description="Unique identifier of the profile picture."
    )


class ProfileImageBGRemoveCommand(ByIdCommand):
    """Command model to initiate background removal  for a specific profile picture."""

    photo_id: UniqueId = Field(
        ..., description="Unique identifier of the profile picture."
    )


class ChangeLanguageCommand(ByIdCommand):
    """Command to change the language."""

    language_id: UniqueId = Field(..., description="Language ID.")
