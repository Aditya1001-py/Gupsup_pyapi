from typing import Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, RemoteEnvironment


class FFMpegLog(SoftDeletedEntity):
    """
    Model representing an FFmpeg log entry generated during video processing.
    """

    __collection__ = "ffmpeglogs"

    message: str = Field(
        ..., description="Main log message or summary of the FFmpeg error."
    )
    stack_trace: Optional[str] = Field(
        default=None, description="Detailed stack trace or error output, if available."
    )
    user_id: str = Field(
        ..., description="ID of the user associated with this log entry."
    )
    environment: RemoteEnvironment = Field(
        ..., description="Deployment environment where the log originated."
    )
    poster_id: str = Field(
        ..., description="ID of the poster or video associated with the log."
    )
    category_id: Optional[str] = Field(
        default=None, description="Optional category ID related to the log context."
    )
    state_id: Optional[str] = Field(
        default=None, description="Optional state ID for grouping or filtering."
    )
    party_id: Optional[str] = Field(
        default=None, description="Optional party ID related to the process context."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the log was created.",
    )
    created_by: str = Field(..., description="User ID who created this log entry.")
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the log was last modified, if any."
    )
    modified_by: Optional[str] = Field(
        default=None, description="User ID who last modified the log, if any."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the log is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field constants for database or code references."""

        MESSAGE = "Message"
        STACK_TRACE = "StackTrace"
        USER_ID = "UserId"
        ENVIRONMENT = "Environment"
        POSTER_ID = "PosterId"
        CATEGORY_ID = "CategoryId"
        STATE_ID = "StateId"
        PARTY_ID = "PartyId"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
