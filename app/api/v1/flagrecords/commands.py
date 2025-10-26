from typing import Optional
from pydantic import Field
from ....schemas.commands import BaseCommand
from ....core.base import UniqueId
from ....models.flagged import FlaggedType
from ....models.poster import PosterType


class AddFlagRecordCommand(BaseCommand):
    """
    Command to add a new flag record with optional context about the content or user.
    """

    type: FlaggedType = Field(
        ..., description="Enum value indicating what is being flagged (user or poster)."
    )
    poster_id: UniqueId = Field(..., description="ID of the flagged poster.")
    poster_type: PosterType = Field(
        ..., description="Type ID representing the kind of poster."
    )
    category_id: Optional[UniqueId] = Field(
        default=None, description="Category associated with the flagged content."
    )
    party_id: Optional[UniqueId] = Field(
        default=None, description="Political party ID related to the content."
    )
    state_id: Optional[UniqueId] = Field(
        default=None, description="State ID related to the content."
    )
    message: str = Field(
        ...,
        min_length=5,
        max_length=2500,
        description="Reason or message for flagging.",
    )
