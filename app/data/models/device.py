from enum import Enum
from typing import Dict, List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import SoftDeletedEntity, RemoteEnvironment, EntityBaseModel
from ...core.base import UniqueId


class DeviceType(Enum):
    """Enum representing the type of device."""

    UNKNOWN = 0
    ANDROID = 100
    IOS = 101


class NotificationErrorModel(EntityBaseModel):
    """Represents a failed notification attempt."""

    notify_id: str = Field(..., description="Failed notification ID.")
    task_id: str = Field(..., description="Task responsible for sending.")
    message_id: int = Field(..., description="Associated message ID.")
    exception: Optional[str] = Field(default=None, description="Error details if any.")
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Created Timestamp.",
    )

    class Fields(SoftDeletedEntity.Fields):
        NOTIFY_ID = "NotifyId"
        TASK_ID = "TaskId"
        MESSAGE_ID = "MessageId"
        EXCEPTION = "Exception"
        CREATED_AT = "CreatedAt"


class Device(SoftDeletedEntity):
    """Model representing a device with authentication and environment details."""

    __collection__ = "devices"

    type_id: int = Field(
        default=DeviceType.UNKNOWN.value,
        description="Device type, such as Unknown, Android, or iOS.",
    )
    parent_id: Optional[UniqueId] = Field(
        default=None, description="ID of the parent device, if applicable."
    )
    fcm_token: Optional[str] = Field(
        default=None,
        description="Firebase Cloud Messaging token for push notifications.",
    )
    identifier: str = Field(..., description="Unique identifier for the device.")
    brand: Optional[str] = Field(
        default=None, description="Device brand (e.g., 'Apple', 'Samsung')."
    )
    model: Optional[str] = Field(
        default=None, description="Device model (e.g., 'iPhone 13', 'Galaxy S21')."
    )
    user_id: Optional[UniqueId] = Field(
        default=None, description="User ID associated with the device."
    )
    login_id: Optional[UniqueId] = Field(
        default=None, description="ID for the login session, if applicable."
    )
    extras: Optional[Dict] = Field(
        default=None, description="Additional data for the device in key-value pairs."
    )
    notification_blocked: bool = Field(
        default=False, description="Indicates whether the notification was blocked."
    )
    failed_notification_count: Optional[int] = Field(
        default=None, description="Total number of failed notification attempts."
    )
    notification_errors: Optional[List[NotificationErrorModel]] = Field(
        default=None,
        description="List containing details of failed notification attempts.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the device record was created.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the device is active."
    )
    remote_environment: Optional[RemoteEnvironment] = Field(
        default=None,
        description="Environment details of the client associated with this device.",
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp of the last modification, if applicable."
    )
    token_modified_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp of the last token modification, if applicable.",
    )

    @property
    def device_type(self) -> DeviceType:
        return DeviceType(self.type_id)

    @device_type.setter
    def device_type(self, _type: DeviceType):
        self.type_id = _type.value

    class Fields(SoftDeletedEntity.Fields):
        TYPE_ID = "TypeId"
        PARENT_ID = "ParentId"
        FCM_TOKEN = "FcmToken"
        IDENTIFIER = "Identifier"
        BRAND = "Brand"
        MODEL = "Model"
        USER_ID = "UserId"
        LOGIN_ID = "LoginId"
        EXTRAS = "Extras"
        NOTIFICATION_BLOCKED = "NotificationBlocked"
        FAILED_NOTIFICATION_COUNT = "FailedNotificationCount"
        NOTIFICATION_ERRORS = "NotificationErrors"
        CREATED_AT = "CreatedAt"
        IS_ACTIVE = "IsActive"
        REMOTE_ENVIRONMENT = "RemoteEnvironment"
        MODIFIED_AT = "ModifiedAt"
        TOKEN_MODIFIED_AT = "TokenModifiedAt"
