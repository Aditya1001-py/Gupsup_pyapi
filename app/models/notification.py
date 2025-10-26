from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional
from pydantic import Field
from .base import SoftDeletedEntity, DfxBaseModel


class NotificationStage(Enum):
    """Enum representing the type of device."""

    CREATED = 100
    PROGRESS = 200
    SENDING = 201
    FAILED = 300
    CANCELED = 320
    COMPLETED = 500
    PARTIAL_COMPLETED = 501


class NotificationType(Enum):
    POSTER = 100
    YOUTUBE = 101
    WEBSITE = 102


class PosterNotifyOptions(DfxBaseModel):
    poster_id: str = Field(...)
    bg_color: str = Field("#43035c")
    font_color: str = Field("#ffffff")
    category_id: Optional[str] = Field(default=None)
    is_political: bool = Field(default=False)
    party_ids: Optional[List[str]] = Field(default=None)
    party_state_maps: Optional[Dict[str, List[str]]] = Field(default=None)


class YoutubeNotifyOptions(DfxBaseModel):
    video_id: str = Field(...)


class WebsiteNotifyOptions(DfxBaseModel):
    url: str = Field(...)


class Notification(SoftDeletedEntity):
    """Model representing a device with authentication and environment details."""

    __collection__ = "notifications"

    stage_id: NotificationStage = Field(...)
    type_id: NotificationType = Field(...)
    title: str = Field(...)
    description: Optional[str] = Field(default=None)
    icon_url: Optional[str] = Field(default=None)
    thumbnail_url: Optional[str] = Field(default=None)
    poster_options: Optional[PosterNotifyOptions] = Field(default=None)
    youtube_options: Optional[YoutubeNotifyOptions] = Field(default=None)
    website_options: Optional[WebsiteNotifyOptions] = Field(default=None)
    remarks: Optional[str] = Field(default=None)
    scheduled_at: datetime = Field(...)
    retry_enabled: bool = Field(default=True)
    retry_limit: Optional[int] = Field(default=None)
    retry_count: Optional[int] = Field(default=None)
    batch_index: Optional[int] = Field(default=None)
    started_at: Optional[datetime] = Field(default=None)
    ended_at: Optional[datetime] = Field(default=None)
    task_count: Optional[int] = Field(default=None)
    success_count: Optional[int] = Field(default=None)
    failed_count: Optional[int] = Field(default=None)
    delivered_count: Optional[int] = Field(default=None)
    open_count: Optional[int] = Field(default=None)
    dismissed_count: Optional[int] = Field(default=None)

    errors: Optional[Dict[int, List[str]]] = Field(default=None)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the state entry was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this entry."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the state entry was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified this entry."
    )


class NotificationTask(SoftDeletedEntity):
    notification_id: str = Field(...)
    success_count: int = Field(default=0)
    failed_count: int = Field(default=0)
    success_index: int = Field(default=0)
    retry_enabled: bool = Field(default=True)
    retry_count: Optional[int] = Field(default=None)
    retry_limit: Optional[int] = Field(default=None)
    results: Dict[str, str] = Field(default=None)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the state entry was created.",
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the state entry was last modified."
    )
