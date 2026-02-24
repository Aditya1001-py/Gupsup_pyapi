from ....data.models.device import Device
from ....core.utils import GenericResult
from ....services.devices import IDeviceService
from ....schemas.responses import MessageResponse
from ....schemas.commands import ByIdCommand
from ....core.base import BaseCommandHandler
from .commands import AddDeviceCommand, ModifyDeviceCommand
from .responses import AddDeviceResponse, RemoveDeviceResponse


class AddDeviceCommandHandler(BaseCommandHandler):
    def __init__(self, device_sevrice: IDeviceService) -> None:
        self._device_sevrice = device_sevrice

    async def handle(
        self, command: AddDeviceCommand
    ) -> GenericResult[AddDeviceResponse]:
        result = await self._device_sevrice.add_async(
            Device(
                identifier=command.identifier,
                fcm_token=command.fcm_token,
                user_id=command.user_id,
                login_id=command.login_id,
                brand=command.device_brand,
                model=command.device_model,
                extras=command.extras,
            )
        )

        if not result.succeeded or result.data is None:
            return GenericResult(succeeded=False, messages=result.messages)

        return GenericResult(
            succeeded=True, data=AddDeviceResponse(device_id=result.data.id)  # type: ignore
        )


class ModifyDeviceCommandHandler(BaseCommandHandler):
    def __init__(self, device_sevrice: IDeviceService) -> None:
        self._device_sevrice = device_sevrice

    async def handle(
        self, command: ModifyDeviceCommand
    ) -> GenericResult[MessageResponse]:
        result = await self._device_sevrice.update_fcm_token_async(
            device_id=command.id, fcm_token=command.fcm_token
        )

        if not result.succeeded:
            return GenericResult(succeeded=False, messages=result.messages)

        return GenericResult(
            succeeded=True,
            data=MessageResponse(messages=["FCM token updated successfully."]),
        )


class RemoveDeviceCommandHandler(BaseCommandHandler):
    def __init__(self, device_sevrice: IDeviceService) -> None:
        self._device_sevrice = device_sevrice

    async def handle(self, command: ByIdCommand) -> GenericResult[RemoveDeviceResponse]:
        result = await self._device_sevrice.remove_device_async(device_id=command.id)

        if not result.succeeded or result.data is None:
            return GenericResult(succeeded=False, messages=result.messages)

        return GenericResult(
            succeeded=True, data=RemoveDeviceResponse(device_id=result.data.id)  # type: ignore
        )
