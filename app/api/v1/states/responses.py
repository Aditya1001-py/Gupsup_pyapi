from pydantic import Field
from typing import List, Optional
from ....schemas.responses import BaseResponse


class StateListItem(BaseResponse):
    """
    Represents a state item with an ID and name.
    """

    id: str = Field(..., description="Unique identifier for the state.")
    name: str = Field(..., description="Name of the state.")
    order: int = Field(default=0, exclude=True)


class StateListResponse(BaseResponse):
    """
    Response model containing lists of states categorized into main and other groups.
    """

    main: List[StateListItem] = Field(
        default_factory=list, description="List of primary states."
    )
    other: List[StateListItem] = Field(
        default_factory=list, description="List of secondary or additional states."
    )


class StateDistrictListItem(BaseResponse):
    """
    Represents a district item within a state.
    """

    id: str = Field(..., description="Unique identifier for the district.")
    name: str = Field(..., description="Name of the district.")
    order: int = Field(default=0, exclude=True)


class StatePartyListItem(BaseResponse):
    """
    Represents a political party item within a state.
    """

    id: str = Field(..., description="Unique identifier for the party.")
    name: str = Field(..., description="Name of the political party.")
    logo_url: Optional[str] = Field(
        default=None, description="URL for the logo of the political party."
    )
    order: int = Field(default=0, exclude=True)
