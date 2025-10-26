from typing import List, Optional
from pydantic import Field
from ....models.iconicleader import IconicLeaderImageType
from ....schemas.responses import BaseResponse


class LeaderImage(BaseResponse):
    """
    Represents a leader image with its type and URL.

    Attributes:
      type_id (IconicLeaderImageType): Type of the leader image.
      image_url (str): URL of the leader image.
    """

    type_id: IconicLeaderImageType = Field(..., description="Type of the leader image.")
    image_url: str = Field(..., description="URL of the leader image.")


class AddLeaderResponse(BaseResponse):
    """
    Represents the response model for iconic leader.

    Attributes:
      id (str): Unique identifier for the leader.
      name (Optional[str]): Name of the leader.
      images (List[LeaderImage]): List of leader images.
      is_private (bool): Indicates whether the leader is private.
    """

    id: str = Field(..., description="Unique identifier for the leader.")
    name: Optional[str] = Field(default=None, description="Name of the leader.")
    images: List[LeaderImage] = Field(
        default_factory=list, description="List of leader images."
    )
    is_private: bool = Field(
        default=False, description="Indicates whether the leader is private."
    )
    is_active: bool = Field(default=False)
