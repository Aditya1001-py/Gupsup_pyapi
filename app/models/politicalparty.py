from dataclasses import dataclass, field
from typing import Dict, List, Optional
from dataclasses_json import LetterCase, dataclass_json
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity


class PoliticalParty(SoftDeletedEntity):
    """Model representing a political party."""

    __collection__ = "politicalparties"

    name: str = Field(..., description="Name of the political party.")
    short_name: Optional[str] = Field(
        default=None, description="Short name or abbreviation of the party."
    )
    logo_url: Optional[str] = Field(
        default=None, description="URL for the party's logo."
    )
    description: Optional[str] = Field(
        default=None, description="Additional description for the political party."
    )
    share_app_image: Optional[str] = Field(
        default=None, description="URL or path to an image for app sharing."
    )
    share_app_text: Optional[str] = Field(
        default=None, description="Text for sharing with the app image."
    )
    template_count: int = Field(
        default=0, description="Number of templates associated with the party."
    )
    poster_count: int = Field(
        default=0, description="Number of posters associated with the party."
    )
    pinned_poster_ids: Optional[List[str]] = Field(
        default=None, description="List of pinned poster IDs."
    )
    pinned_poster_state_maps: Optional[Dict[str, List[str]]] = Field(
        default=None, description="Mapping of poster states to lists of poster IDs."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the entry was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this entry."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the entry was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified this entry."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the political party is active."
    )

    class Fields(SoftDeletedEntity.Fields):
        NAME = "Name"
        SHORT_NAME = "ShortName"
        LOGO_URL = "LogoUrl"
        DESCRIPTION = "Description"
        SHARE_APP_IMAGE = "ShareAppImage"
        SHARE_APP_TEXT = "ShareAppText"
        TEMPLATE_COUNT = "TemplateCount"
        POSTER_COUNT = "PosterCount"
        PINNED_POSTER_IDS = "PinnedPosterIds"
        PINNED_POSTER_STATE_MAPS = "PinnedPosterStateMaps"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class PoliticalPartyLeader(SoftDeletedEntity):
    """Model representing the association between a political party and its leaders."""

    __collection__ = "politicalpartyleaders"

    party_id: str = Field(..., description="ID of the associated political party.")
    leader_id: str = Field(..., description="ID of the associated leader.")
    state_ids: List[str] = Field(
        default_factory=list, description="List of associated state IDs."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this association."
    )
    is_public: bool = Field(
        default=False, description="Indicates whether this leader's details are public."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the entry was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this entry."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the entry was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified this entry."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the association is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        PARTY_ID = "PartyId"
        LEADER_ID = "LeaderId"
        STATE_IDS = "StateIds"
        SORTING_ORDER = "SortingOrder"
        IS_PUBLIC = "IsPublic"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class PoliticalPartyTemplate(SoftDeletedEntity):
    """Model representing the templates associated with a political party."""

    __collection__ = "politicalpartytemplates"

    party_id: str = Field(..., description="ID of the associated political party.")
    template_id: str = Field(..., description="ID of the associated template.")
    template_colors: Optional[str] = Field(
        default=None, description="Colors configuration for the template."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this association."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the association is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        PARTY_ID = "PartyId"
        TEMPLATE_ID = "TemplateId"
        TEMPLATE_COLORS = "TemplateColors"
        SORTING_ORDER = "SortingOrder"
        IS_ACTIVE = "IsActive"


class PoliticalPartyPoster(SoftDeletedEntity):
    """Model representing the posters associated with a political party."""

    __collection__ = "politicalpartyposters"

    party_id: str = Field(..., description="ID of the associated political party.")
    poster_id: str = Field(..., description="ID of the associated poster.")
    template_ids: Optional[List[str]] = Field(
        default=None, description="List of allowed template IDs for the poster."
    )
    state_ids: Optional[List[str]] = Field(
        default=None, description="List of allowed state IDs for the poster."
    )
    is_published: bool = Field(
        default=False, description="Indicates if the poster is published."
    )
    published_at: Optional[datetime] = Field(
        default=None, description="When the poster was published under this mapping."
    )
    published_by: Optional[str] = Field(
        default=None, description="User who published the poster under this mapping."
    )
    expired_at: Optional[datetime] = Field(
        default=None,
        description="When the poster visibility under this mapping expires.",
    )
    language_ids: Optional[List[str]] = Field(
        default=None, description="List of associated language IDs."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the association is currently active."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the entry was created.",
    )
    created_by: str = Field(..., description="User who created the mapping.")
    modified_at: Optional[datetime] = Field(
        default=None, description="When the mapping was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User who last modified the mapping."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database operations or references."""

        PARTY_ID = "PartyId"
        POSTER_ID = "PosterId"
        TEMPLATE_IDS = "TemplateIds"
        STATE_IDS = "StateIds"
        IS_PUBLISHED = "IsPublished"
        PUBLISHED_AT = "PublishedAt"
        PUBLISHED_BY = "PublishedBy"
        EXPIRED_AT = "ExpiredAt"
        LANGUAGE_IDS = "LanguageIds"
        IS_ACTIVE = "IsActive"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"


@dataclass_json(letter_case=LetterCase.CAMEL)  # type: ignore
@dataclass
class PoliticalPartyTemplateColorsJsonModel:
    name: str
    designation: str
    social_links: str
    contacts: str
    phone: Optional[str] = None
    email: Optional[str] = None
    backgrounds: List[str] = field(default_factory=list)
    others: Optional[List[str]] = None
