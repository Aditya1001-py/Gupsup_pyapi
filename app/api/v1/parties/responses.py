from pydantic import Field
from typing import Optional, List
from ....schemas.responses import BaseResponse
from ....models.iconicleader import IconicLeaderImageType


class LeaderImage(BaseResponse):
    """
    Represents a leader image with its type and URL.
    """

    type_id: IconicLeaderImageType = Field(..., description="Type of the leader image.")
    image_url: str = Field(..., description="URL of the leader image.")


class TemplateColors(BaseResponse):
    """
    Defines color configurations for a template.
    """

    name: str = Field(default="#000000", description="Text color for the name field.")
    designation: str = Field(
        default="#000000", description="Text color for the designation field."
    )
    social_links: str = Field(
        default="#000000", description="Text color for social media links."
    )
    contacts: str = Field(
        default="#000000", description="Text color for contact details."
    )
    phone: str = Field(default="#000000", description="Text color for contact details.")
    email: str = Field(default="#000000", description="Text color for contact details.")
    backgrounds: List[str] = Field(
        default_factory=list, description="List of available background colors."
    )
    others: Optional[List[str]] = Field(
        default=None, description="Additional custom colors."
    )


class ByIdLeaderItem(BaseResponse):
    """
    Represents a leader item with ID, name, images, and privacy status.
    """

    id: str = Field(..., description="Unique identifier for the leader.")
    name: Optional[str] = Field(default=None, description="Name of the leader.")
    images: List[LeaderImage] = Field(
        default_factory=list, description="List of leader images."
    )
    is_private: bool = Field(
        default=False, description="Indicates whether the leader is private."
    )


class ByIdTemplateItem(BaseResponse):
    """
    Represents a template item with ID and color configuration.
    """

    id: str = Field(..., description="Unique identifier for the template.")
    colors: TemplateColors = Field(
        default_factory=TemplateColors,
        description="Color configuration for the template.",
    )
    order: int = Field(default=0, exclude=True)


class ByIdResponse(BaseResponse):
    """
    Represents the detailed response by ID.
    """

    id: str = Field(..., description="Unique identifier for the entity.")
    name: str = Field(..., description="Name of the entity.")
    short_name: Optional[str] = Field(
        default=None, description="Short name of the entity."
    )
    logo_url: Optional[str] = Field(
        default=None, description="URL of the entity's logo."
    )
    templates: List[ByIdTemplateItem] = Field(
        default_factory=list, description="List of associated templates."
    )
    leaders: List[ByIdLeaderItem] = Field(
        default_factory=list, description="List of associated leaders."
    )
