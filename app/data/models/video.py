from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import Field

from ...core.base import UniqueId
from ...schemas.enums import Visibility
from .base import SoftDeletedEntity, AuditableEntity


class VideoProvider(Enum):
    """Enum representing different video hosting providers."""

    BUNNY = 101
    YOUTUBE = 100


class VideoType(Enum):

    VOD = 100
    LIVE = 101


class VideoStatus(Enum):
    """Enum representing different statuses of a video."""

    CREATED = 100
    UPLOADING = 101
    PROCESSING = 102
    READY = 103
    FAILED = 104


class Video(SoftDeletedEntity, AuditableEntity):
    """Model representing a video entity with properties and relationships."""

    __collection__ = "videos"

    provider_id: int = Field(..., description="Video hosting provider ID.")
    provider_video_id: Optional[str] = Field(
        default=None, description="Unique video ID from the provider."
    )
    title: str = Field(..., description="Title of the video.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the video."
    )
    type_id: int = Field(..., description="Type of the video (VOD or LIVE).")
    visibility_id: int = Field(
        default=Visibility.DRAFT.value, description="Visibility status of the video."
    )
    duration_seconds: int = Field(
        default=0, description="Duration of the video in seconds."
    )
    is_published: bool = Field(
        default=False, description="Indicates whether the video is published."
    )
    published_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the video was published."
    )
    published_by: Optional[UniqueId] = Field(
        default=None, description="User ID of who published the video."
    )
    is_live: Optional[bool] = Field(
        default=None, description="Indicates if the video is currently live."
    )
    live_started_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the live video started."
    )
    live_ended_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the live video ended."
    )
    status_id: int = Field(
        default=VideoStatus.CREATED.value,
        description="Current processing status of the video.",
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field constants for database operations or references."""

        PROVIDER_ID = "ProviderId"
        PROVIDER_VIDEO_ID = "ProviderVideoId"
        TITLE = "Title"
        DESCRIPTION = "Description"
        TYPE_ID = "TypeId"
        IS_ACTIVE = "IsActive"
