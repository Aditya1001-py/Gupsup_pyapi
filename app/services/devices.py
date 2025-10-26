from bson import ObjectId
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from ..db.repository import Repository
from ..models.base import RemoteEnvironment
from ..models.device import Device, DeviceType
from ..dtos.common import GenericResult
from ..dtos.contexts import RequestContext


class IDeviceService(ABC):
    """
    Interface for managing device-related operations such as
    registration, FCM token updates, and device removal.
    """

    @abstractmethod
    async def add_async(self, device: Device) -> GenericResult[Device]:
        """
        Register a new device into the system.

        Args:
          device (Device): The device to be added.

        Returns:
          GenericResult containing the added Device.
        """
        raise NotImplementedError()

    @abstractmethod
    async def update_fcm_token_async(
        self, device_id: str, fcm_token: str
    ) -> GenericResult[Device]:
        """
        Update the FCM token for a registered device.

        Args:
          device_id (str): The unique ID of the device.
          fcm_token (str): The new FCM token to be associated.

        Returns:
          GenericResult containing the updated Device.
        """
        raise NotImplementedError()

    @abstractmethod
    async def remove_device_async(self, device_id: str) -> GenericResult[Device]:
        """
        Remove a registered device from the system.

        Args:
          device_id (str): The unique ID of the device to be removed.

        Returns:
          GenericResult containing the removed Device.
        """
        raise NotImplementedError()


class DeviceService(IDeviceService):
    def __init__(
        self, request_ctx: RequestContext, device_repo: Repository[Device]
    ) -> None:
        self._request_ctx = request_ctx
        self._device_repo = device_repo

    # region Methods

    async def add_async(self, device: Device) -> GenericResult[Device]:
        try:
            device_collection = self._device_repo.get_async_collection()
            # Fetch the parent device
            parent_result = await device_collection.find_one(
                {
                    Device.Fields.IDENTIFIER: device.identifier,
                    Device.Fields.PARENT_ID: None,
                    Device.Fields.DELETED: False,
                }
            )
            parent_device = (
                self._device_repo.to_entity(parent_result) if parent_result else None
            )

            # If parent exists and no user/login info is provided, update parent directly
            if parent_device and not device.user_id and not device.login_id:
                parent_device.is_active = True
                parent_device.modified_at = datetime.now(timezone.utc)
                parent_device.fcm_token = device.fcm_token
                await self._device_repo.update_async(parent_device)
                return GenericResult(succeeded=True, data=parent_device)

            # Create a new device entry
            device.id = str(ObjectId())
            device.parent_id = parent_device.id if parent_device else None
            device.remote_environment = RemoteEnvironment.from_context(
                self._request_ctx
            )
            if device.type_id == DeviceType.UNKNOWN:
                device.type_id = DeviceType.ANDROID.value

            await self._device_repo.insert_async(device)

            # Deactivate the parent device if applicable
            if parent_device and device.user_id and device.login_id:
                await device_collection.update_one(
                    {Device.Fields.ID: parent_device.id},
                    {
                        "$set": {
                            Device.Fields.IS_ACTIVE: False,
                            Device.Fields.MODIFIED_AT: datetime.now(timezone.utc),
                        }
                    },
                )

            return GenericResult(succeeded=True, data=device)

        except Exception as e:
            return GenericResult(
                succeeded=False,
                messages=[f"An error occurred while adding device: {str(e)}"],
            )

    async def update_fcm_token_async(
        self, device_id: str, fcm_token: str
    ) -> GenericResult[Device]:
        try:
            # Fetch the device
            device = await self._device_repo.get_by_id_async(device_id, False)
            if not device:
                return GenericResult(
                    succeeded=False,
                    messages=[f"No device found for this ID: {device_id}"],
                )

            device.fcm_token = fcm_token
            device.modified_at = datetime.now(timezone.utc)

            # Update the FCM token for all documents with the same identifier
            await self._device_repo.get_async_collection().update_many(
                {
                    Device.Fields.IDENTIFIER: device.identifier,
                    Device.Fields.DELETED: False,
                },
                {
                    "$set": {
                        Device.Fields.FCM_TOKEN: device.fcm_token,
                        Device.Fields.NOTIFICATION_BLOCKED: False,
                        Device.Fields.FAILED_NOTIFICATION_COUNT: 0,
                        Device.Fields.MODIFIED_AT: device.modified_at,
                        Device.Fields.TOKEN_MODIFIED_AT: device.modified_at,
                    }
                },
            )

            return GenericResult(succeeded=True, data=device)

        except Exception as e:
            return GenericResult(
                succeeded=False,
                messages=[f"An error occurred while updating FCM token: {str(e)}"],
            )

    async def remove_device_async(self, device_id: str) -> GenericResult[Device]:
        try:
            # Fetch the device
            device = await self._device_repo.get_by_id_async(device_id, False)
            if not device:
                return GenericResult(
                    succeeded=False,
                    messages=[f"No device found for this ID: {device_id}"],
                )

            # If the device has no parent, return it directly
            if not device.parent_id:
                return GenericResult(succeeded=True, data=device)

            await self._device_repo.delete_async(device)
            result = await self._device_repo.get_async_collection().find_one_and_update(
                filter={Device.Fields.ID: device.parent_id},
                update={
                    "$set": {
                        Device.Fields.IS_ACTIVE: True,
                        Device.Fields.MODIFIED_AT: datetime.now(timezone.utc),
                    }
                },
                return_document=True,
            )
            device = self._device_repo.to_entity(result)

            return GenericResult(succeeded=True, data=device)

        except Exception as e:
            return GenericResult(
                succeeded=False,
                messages=[f"An error occurred while removing the device: {str(e)}"],
            )

    # endregion
