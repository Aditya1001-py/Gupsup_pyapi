from typing import Optional
from fastapi import HTTPException
from logging import getLogger
from pydantic import Field
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from ....schemas.enums import Platform
from ....schemas.commands import BaseCommand
from ....schemas.responses import BaseResponse
from ....schemas.base import CampaignTrackingModel
from ....schemas.context import UserContext, RequestContext
from ....services.devices import IDeviceService
from ....core.base import BaseCommandHandler
from ....data.models.device import DeviceType


_LOGGER = getLogger(__name__)


class AddDeviceCommand(BaseCommand):
    """
    Command to add a new device with optional user and device details.
    """

    identifier: str = Field(
        ..., min_length=1, max_length=100, description="Unique device identifier."
    )
    device_brand: Optional[str] = Field(
        default=None, min_length=1, max_length=100, description="Device brand."
    )
    device_model: Optional[str] = Field(
        default=None, min_length=1, max_length=100, description="Device model."
    )
    advertising_id: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Advertising ID for the device.",
    )
    campaign: Optional[CampaignTrackingModel] = Field(
        default=None, description="Campaign tracking information."
    )


class AddDeviceResponse(BaseResponse):
    """Response model for device registration."""

    device_id: str = Field(
        ..., description="Unique identifier for the registered device."
    )


class AddDeviceCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        device_service: IDeviceService,
    ) -> None:
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._device_service = device_service

    async def handle(self, command: AddDeviceCommand) -> AddDeviceResponse:
        """Handle device registration command.

        Args:
            command: Add device command containing device details

        Returns:
            AddDeviceResponse with registered device ID

        Raises:
            HTTPException: If device registration fails
        """
        _LOGGER.info(
            f"Handling AddDeviceCommand for user {self._user_ctx.id}, "
            f"identifier: {command.identifier}"
        )

        try:
            # Determine device type from platform
            if self._request_ctx.platform == Platform.ANDROID:
                device_type = DeviceType.ANDROID
            elif self._request_ctx.platform == Platform.IOS:
                device_type = DeviceType.IOS
            else:
                device_type = DeviceType.UNKNOWN

            device_id = await self._device_service.add_async(
                type=device_type,
                identifier=command.identifier,
                user_id=self._user_ctx.id,
                login_id=self._user_ctx.login_id,
                brand=command.device_brand,
                model=command.device_model,
                advertising_id=command.advertising_id,
                campaign=command.campaign,
            )

            _LOGGER.info(
                "AddDeviceCommand handled successfully for user ID: %s, Identifier: %s",
                self._user_ctx.id,
                command.identifier,
            )

            return AddDeviceResponse(device_id=str(device_id))

        except Exception as exc:
            _LOGGER.exception(
                f"Error handling AddDeviceCommand for user {self._user_ctx.id}: {exc}"
            )
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=["An error occurred while adding the device.", str(exc)],
            )
