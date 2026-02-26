from fastapi import HTTPException
from pydantic import Field
from logging import getLogger
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR
from ....schemas.commands import ByIdCommand
from ....schemas.responses import BaseResponse
from ....services.devices import IDeviceService
from ....core.base import BaseCommandHandler

_LOGGER = getLogger(__name__)


class RemoveDeviceCommand(ByIdCommand):
    """
    Command to remove a registered device by its unique ID.
    """

    pass


class RemoveDeviceResponse(BaseResponse):
    """
    Response model after deleting a device.
    """

    device_id: str = Field(..., description="ID of the current device.")


class RemoveDeviceCommandHandler(BaseCommandHandler):
    def __init__(self, device_service: IDeviceService) -> None:
        self._device_service = device_service

    async def handle(self, command: RemoveDeviceCommand) -> RemoveDeviceResponse:
        _LOGGER.info("Handling RemoveDeviceCommand for device ID: %s", command.id)

        try:
            device_id = await self._device_service.remove_async(id=command.id)
            return RemoveDeviceResponse(device_id=str(device_id))
        except Exception as exc:
            _LOGGER.exception("Error handling RemoveDeviceCommand: %s", exc)
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An error occurred while removing the device.",
                    str(exc),
                ],
            )
