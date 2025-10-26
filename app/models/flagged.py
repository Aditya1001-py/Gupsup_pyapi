from enum import Enum
from typing import Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity
from .poster import PosterType


class FlaggedType(Enum):
    USER = 100
    POSTER = 101


class FlagRecord(SoftDeletedEntity):
    """Record of a flag raised by a user against a poster or another user."""

    __collection__ = "flagrecords"

    type_id: int = Field(
        ..., description="Enum value indicating what is being flagged (user or poster)."
    )
    poster_id: str = Field(..., description="ID of the flagged poster or user.")
    poster_type_id: int = Field(
        ..., description="Type ID representing the kind of poster."
    )
    case_id: str = Field(..., description="")
    category_id: Optional[str] = Field(
        default=None, description="Category associated with the flagged content."
    )
    party_id: Optional[str] = Field(
        default=None, description="Political party ID related to the content."
    )
    state_id: Optional[str] = Field(
        default=None, description="State ID related to the content."
    )
    message: str = Field(..., description="Reason or message for flagging.")
    user_id: str = Field(..., description="ID of the user who raised the flag.")
    ip_address: Optional[str] = Field(default=None, description="")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the flag was created.",
    )
    created_by: str = Field(
        ..., description="ID of the user who created this flag record."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the flag record was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="ID of the user who last modified the flag record."
    )
    is_active: bool = Field(
        default=True, description="Indicates whether this flag record is active."
    )
    
    
    @property
    def type(self) -> FlaggedType:
        return FlaggedType(self.type_id)

    @type.setter
    def type(self, _type: FlaggedType):
        self.type_id = _type.value

    @property
    def poster_type(self) -> PosterType:
        return PosterType(self.poster_type_id)

    @poster_type.setter
    def poster_type(self, _type: PosterType):
        self.poster_type_id = _type.value

    class F(SoftDeletedEntity.Fields):
        """Field constants for consistent reference in queries or filtering."""

        TYPE_ID = "type_id"
        POSTER_ID = "poster_id"
        POSTER_TYPE_ID = "poster_type_id"
        CATEGORY_ID = "category_id"
        PARTY_ID = "party_id"
        STATE_ID = "state_id"
        MESSAGE = "message"
        USER_ID = "user_id"
        CREATED_AT = "created_at"
        CREATED_BY = "created_by"
        MODIFIED_AT = "modified_at"
        MODIFIED_BY = "modified_by"
        IS_ACTIVE = "is_active"
