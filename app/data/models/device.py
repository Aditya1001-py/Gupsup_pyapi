from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import Field
from datetime import datetime, timezone
from .base import (
    SoftDeletedEntity,
    RequestEnvironment,
    EntityBaseModel,
    AuditableEntity,
    CampaignTracking,
)
from ...core.base import UniqueId


class DeviceType(Enum):
    """Enum representing the type of device."""

    UNKNOWN = 0
    ANDROID = 100
    IOS = 101


class NotificationErrorModel(EntityBaseModel):
    """Represents a failed notification delivery attempt with error details and tracking information."""

    message_id: int = Field(
        ..., description="Unique identifier of the message that failed to deliver."
    )
    notification_id: str = Field(
        ..., description="Unique identifier of the failed notification attempt."
    )
    notification_task_id: str = Field(
        ...,
        description="Identifier of the background task responsible for sending the notification.",
    )
    exception: Optional[str] = Field(
        default=None,
        description="Detailed error message or exception information if available.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the notification failure was recorded.",
    )

    class F:
        """Database field names for NotificationErrorModel."""

        MESSAGE_ID = "MessageId"
        NOTIFICATION_ID = "NotificationId"
        NOTIFICATION_TASK_ID = "NotificationTaskId"
        EXCEPTION = "Exception"
        CREATED_AT = "CreatedAt"


class Device(SoftDeletedEntity, AuditableEntity):
    """Model representing a user device with authentication tokens and environment details for push notifications."""

    __collection__ = "devices"

    type_id: int = Field(
        default=DeviceType.UNKNOWN.value,
        description="Numeric identifier for device type (Unknown, Android, or iOS).",
    )
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Unique ObjectId of the parent device, if applicable."
    )
    fcm_token: Optional[str] = Field(
        default=None,
        description="Firebase Cloud Messaging token used for push notifications.",
    )
    identifier: str = Field(
        ..., description="Unique hardware or software identifier for the device."
    )
    brand: Optional[str] = Field(
        default=None,
        description="Device manufacturer brand (e.g., 'Apple', 'Samsung', 'Google').",
    )
    model: Optional[str] = Field(
        default=None,
        description="Device model name (e.g., 'iPhone 15 Pro', 'Galaxy S24 Ultra').",
    )
    user_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique ObjectId of the user associated with this device.",
    )
    login_id: Optional[UniqueId] = Field(
        default=None, description="Unique ObjectId of the current login session."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional metadata for the device stored as key-value pairs.",
    )
    notification_blocked: bool = Field(
        default=False,
        description="Indicates whether push notifications are blocked for this device.",
    )
    failed_notification_count: Optional[int] = Field(
        default=None,
        description="Total count of failed notification delivery attempts.",
    )
    notification_errors: Optional[List[NotificationErrorModel]] = Field(
        default=None,
        description="Historical list of failed notification attempts with error details.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether the device is currently active and available.",
    )
    request_environment: Optional[RequestEnvironment] = Field(
        default=None,
        description="Environment details of the client associated with this device.",
    )
    token_update_timestamps: Optional[List[datetime]] = Field(
        default=None,
        description="Timestamps recording each time the FCM token was updated.",
    )
    app_install_timestamps: Optional[List[datetime]] = Field(
        default=None,
        description="Timestamps recording each time the app was installed on the device.",
    )
    ios_advertising_id: Optional[str] = Field(
        default=None,
        max_length=100,
        description="iOS Advertising ID for the device.",
    )
    android_advertising_id: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Android Advertising ID for the device.",
    )
    campaign: Optional[CampaignTracking] = Field(
        default=None, description="Campaign tracking information."
    )

    @property
    def device_type(self) -> DeviceType:
        return DeviceType(self.type_id)

    @device_type.setter
    def device_type(self, _type: DeviceType):
        self.type_id = _type.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Device model."""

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
        IS_ACTIVE = "IsActive"
        REQUEST_ENVIRONMENT = "RequestEnvironment"
        TOKEN_UPDATE_TIMESTAMPS = "TokenUpdateTimestamps"
        APP_INSTALL_TIMESTAMPS = "AppInstallTimestamps"
        IOS_ADVERTISING_ID = "IosAdvertisingId"
        ANDROID_ADVERTISING_ID = "AndroidAdvertisingId"
        CAMPAIGN = "Campaign"
