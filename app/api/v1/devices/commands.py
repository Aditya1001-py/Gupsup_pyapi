from typing import Dict, Optional
from pydantic import Field, field_validator
from ....schemas.commands import BaseCommand, ByIdCommand
from ....core.base import UniqueId


class AddDeviceCommand(BaseCommand):
    """
    Command to add a new device with optional user and device details.
    """

    fcm_token: str = Field(
        ..., max_length=500, description="FCM token for push notifications."
    )
    identifier: str = Field(
        ..., max_length=100, description="Unique device identifier."
    )
    user_id: Optional[UniqueId] = Field(
        default=None, description="User ID associated with the device."
    )
    login_id: Optional[UniqueId] = Field(
        default=None, description="Login ID associated with the device."
    )
    device_brand: Optional[str] = Field(
        default=None, max_length=100, description="Device brand."
    )
    device_model: Optional[str] = Field(
        default=None, max_length=100, description="Device model."
    )
    extras: Optional[Dict[str, str]] = Field(
        default=None, description="Additional details about the device."
    )

    @field_validator("extras", mode="after")
    def validate_extras(
        cls, value: Optional[Dict[str, str]]
    ) -> Optional[Dict[str, str]]:
        if value is None:
            return value

        for key, val in value.items():
            if len(key) > 125:
                raise ValueError(
                    f"Key '{key}' exceeds maximum length of 125 characters."
                )
            if len(val) > 255:
                raise ValueError(
                    f"Value for key '{key}' exceeds maximum length of 255 characters."
                )

        return value


class ModifyDeviceCommand(ByIdCommand):
    """
    Command to modify an existing device's details, such as FCM token.
    """

    fcm_token: str = Field(
        ..., max_length=500, description="New FCM token for push notifications."
    )
