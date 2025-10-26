from typing import Optional, List
from pydantic import Field
from ....schemas.responses import BaseResponse
from ....enums.common import FontStyleType
from ....models.iconicleader import IconicLeaderImageType
from ....models.poster import PosterType


class TextStyleConfig(BaseResponse):
    """
    Configuration for text styling, including font size, style, and color.
    """

    font_size: Optional[int] = Field(
        default=None, description="The font size of the text."
    )
    font_style: Optional[FontStyleType] = Field(
        default=None,
        description="The font style of the text (e.g., Regular, Bold, Italic).",
    )
    color: str = Field(
        default="#000000",
        description="The color of the text, represented as a hex code.",
    )


class StyleConfigWithLimit(TextStyleConfig):
    """
    Extended text style configuration with a limit on associated elements.
    """

    limits: int = Field(
        ..., description="Maximum number of items allowed for this style configuration."
    )


class TemplateListItemPartyConfig(BaseResponse):
    """
    Configuration for party-related settings in the template.
    """

    allow_leaders: bool = Field(
        default=False, description="Indicates whether iconic leader images are allowed."
    )
    leaders_limit: Optional[int] = Field(
        default=None,
        description="Maximum number of iconic leaders allowed (if applicable).",
    )
    leaders_image_type: Optional[IconicLeaderImageType] = Field(
        default=None,
        description="The type of iconic leader images allowed (e.g., Circular, Square).",
    )
    allow_party_logo: bool = Field(
        default=False,
        description="Indicates whether the party logo is allowed in the template.",
    )


class TemplateListItem(BaseResponse):
    """
    Represents a single item in the template list, containing styling configurations and other settings.
    """

    id: str = Field(..., description="Unique identifier for the template list item.")
    title: str = Field(..., description="The title or name of the poster template.")
    description: Optional[str] = Field(
        default=None, description="A brief description of the poster template."
    )
    name_config: TextStyleConfig = Field(
        default_factory=TextStyleConfig,
        description="Styling configuration for the name text.",
    )
    designation_config: TextStyleConfig = Field(
        default_factory=TextStyleConfig,
        description="Styling configuration for the designation text.",
    )
    party_config: TemplateListItemPartyConfig = Field(
        default_factory=TemplateListItemPartyConfig,
        description="Settings related to party configurations, such as leaders and logos.",
    )
    social_links_config: StyleConfigWithLimit = Field(
        default_factory=lambda: StyleConfigWithLimit(limits=1),
        description="Styling configuration for social media links with a limit on the number of links.",
    )

    # we have to remove this next version
    contacts_config: StyleConfigWithLimit = Field(
        default_factory=lambda: StyleConfigWithLimit(limits=1),
        description="Styling configuration for contact details with a limit on the number of contacts.",
    )
    email_config: TextStyleConfig = Field(
        default_factory=TextStyleConfig,
        description="Configuration for styling the email text.",
    )
    phone_config: TextStyleConfig = Field(
        default_factory=TextStyleConfig,
        description="Configuration for styling the phone number text.",
    )
    dp_size: int = Field(
        default=0, description="The default size for the display picture."
    )
    bg_colors: List[str] = Field(
        default_factory=list,
        description="List of background colors available for the template.",
    )
    other_colors: Optional[List[str]] = Field(
        default=None,
        description="List of additional custom colors available for the template.",
    )
    allowed_poster_types: List[PosterType] = Field(
        default_factory=list,
        description="List of allowed poster types for the template.",
    )
