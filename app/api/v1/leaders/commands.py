from typing import List
from pydantic import Field
from ....models.iconicleader import IconicLeaderImageType
from ....schemas.commands import BaseImageUploadCommand, BaseCommand, ByIdCommand
from ....core.base import UniqueId


class LeaderImageUpload(BaseImageUploadCommand):
    """Represents an image upload command for a leader's profile."""

    type_id: IconicLeaderImageType = Field(..., description="Type of leader image.")


class AddLeaderCommand(BaseCommand):
    """Command to add a new leader."""

    party_id: UniqueId = Field(
        ..., description="Unique identifier for the party associated with the leader."
    )
    state_id: UniqueId = Field(
        ..., description="Unique identifier for the state associated with the leader."
    )
    images: List[LeaderImageUpload] = Field(
        ...,
        description="A list of image types associated with the leader's profile image.",
    )
    is_active: bool = Field(
        default=False, description="Indicates if the leader is active."
    )


class RemoveLeaderCommand(ByIdCommand):
    """Command to remove a leader."""

    party_id: UniqueId = Field(
        ..., description="Unique identifier for the party associated with the leader."
    )
    state_id: UniqueId = Field(
        ..., description="Unique identifier for the state associated with the leader."
    )
