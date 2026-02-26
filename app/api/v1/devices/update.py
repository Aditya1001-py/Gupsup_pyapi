from typing import Optional
from fastapi import HTTPException
from pydantic import Field
from logging import getLogger
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR
from ....schemas.commands import ByIdCommand
from ....schemas.responses import BaseResponse
from ....schemas.base import CampaignTrackingModel
from ....core.base import BaseCommandHandler
from ....services.devices import IDeviceService

_LOGGER = getLogger(__name__)


class ModifyDeviceCommand(ByIdCommand):
    """
    Command to modify an existing device's details, such as FCM token.
    """

    fcm_token: Optional[str] = Field(
        default=None, max_length=400, description="FCM token for the device."
    )
    advertising_id: Optional[str] = Field(
        default=None,
        max_length=36,
        min_length=24,
        description="Advertising ID for the device.",
    )
    campaign: Optional[CampaignTrackingModel] = Field(
        default=None, description="Campaign tracking information."
    )


class ModifyDeviceResponse(BaseResponse):
    """
    Response model after deleting a device.
    """

    message: str = Field(..., description="Confirmation message after device updation.")


class ModifyDeviceCommandHandler(BaseCommandHandler):
    def __init__(self, device_service: IDeviceService) -> None:
        self._device_service = device_service

    async def handle(self, command: ModifyDeviceCommand) -> ModifyDeviceResponse:
        _LOGGER.info("Handling ModifyDeviceCommand for device ID: %s", command.id)
        try:
            await self._device_service.update_async(
                id=command.id,
                fcm_token=command.fcm_token,
                advertising_id=command.advertising_id,
                campaign=command.campaign,
            )

            return ModifyDeviceResponse(message="Device updated successfully.")

        except Exception as exc:
            _LOGGER.exception("Error handling ModifyDeviceCommand: %s", exc)
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=["An error occurred while updating the device.", str(exc)],
            )
