from typing import List, Optional, Union
from bson import ObjectId
from logging import getLogger
from abc import ABC, abstractmethod
from pymongo import UpdateMany, UpdateOne
from ..data.repository import Repository
from ..data.models.base import RequestEnvironment, CampaignTracking
from ..data.models.device import Device, DeviceType
from ..schemas.context import RequestContext, UserContext
from ..schemas.base import CampaignTrackingModel
from ..core.utils import datetime_now
from ..core.base import UniqueId


_LOGGER = getLogger(__name__)


class IDeviceService(ABC):
    """
    Interface for managing device-related operations such as
    registration, FCM token updates, and device removal.
    """

    @abstractmethod
    async def add_async(
        self,
        type: DeviceType,
        identifier: str,
        user_id: Optional[UniqueId] = None,
        login_id: Optional[UniqueId] = None,
        brand: Optional[str] = None,
        model: Optional[str] = None,
        advertising_id: Optional[str] = None,
        campaign: Optional[CampaignTrackingModel] = None,
    ) -> UniqueId:
        """
        Register a new device into the system with hierarchy support.

        Args:
            type: The device type (Android, iOS, etc.)
            identifier: Unique hardware/software identifier for the device
            user_id: Optional user ID to associate with the device
            login_id: Optional login session ID
            brand: Optional device manufacturer brand
            model: Optional device model name
            advertising_id: Optional platform-specific advertising ID
            campaign: Optional campaign tracking information

        Returns:
            UniqueId: The ID of the registered device (parent or new device)

        Raises:
            Exception: If device registration fails
        """
        raise NotImplementedError()

    @abstractmethod
    async def update_async(
        self,
        id: UniqueId,
        fcm_token: Optional[str] = None,
        advertising_id: Optional[str] = None,
        campaign: Optional[CampaignTrackingModel] = None,
    ) -> None:
        """
        Update device information including FCM token, advertising ID, and campaign data.

        Args:
            id: The unique ID of the device to update
            fcm_token: Optional new FCM token for push notifications
            advertising_id: Optional platform-specific advertising ID
            campaign: Optional campaign tracking information

        Returns:
            None

        Raises:
            ValueError: If device not found or invalid data provided
        """
        raise NotImplementedError()

    @abstractmethod
    async def remove_async(self, id: UniqueId) -> UniqueId:
        """
        Deactivate a device and reactivate its parent device if applicable.

        Args:
            id: The unique ID of the device to remove/deactivate

        Returns:
            UniqueId: The ID of the reactivated parent device or original device ID

        Raises:
            ValueError: If device not found
        """
        raise NotImplementedError()


class DeviceService(IDeviceService):
    """
    Service for managing device lifecycle with hierarchical support.

    Handles device registration, updates, and removal with parent-child
    relationships for managing device state across user sessions and
    campaign tracking for marketing attribution.
    """

    def __init__(
        self,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        device_repo: Repository[Device],
    ) -> None:
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._device_repo = device_repo

    # region Methods

    async def add_async(
        self,
        type: DeviceType,
        identifier: str,
        user_id: Optional[UniqueId] = None,
        login_id: Optional[UniqueId] = None,
        brand: Optional[str] = None,
        model: Optional[str] = None,
        advertising_id: Optional[str] = None,
        campaign: Optional[CampaignTrackingModel] = None,
    ) -> UniqueId:
        """
        Register a new device with hierarchy support and campaign tracking.

        If a parent device exists and no user/login context provided, reactivates parent.
        Otherwise creates new device with optional parent-child relationship.
        """
        _LOGGER.debug(
            f"Registering device - Type: {type}, Identifier: {identifier[:8]}..."
        )

        now = datetime_now()
        user_ctx_identity = (
            ObjectId(self._user_ctx.identity)
            if self._user_ctx.is_authenticated
            else ObjectId(UserContext.guest_context().identity)
        )
        campaign_tracking = CampaignTracking.from_model(campaign)
        collection = self._device_repo.get_async_collection()

        # Check for existing parent device
        parent_doc = await collection.find_one(
            {
                Device.F.IDENTIFIER: identifier,
                Device.F.PARENT_ID: None,
                Device.F.DELETED: False,
            },
            {Device.F.ID: 1},
        )
        parent_id = ObjectId(parent_doc[Device.F.ID]) if parent_doc else None

        # Reactivate existing parent device if no user context provided
        if parent_id and not user_id and not login_id:
            _LOGGER.debug(f"Reactivating existing parent device: {parent_id}")
            updates = {
                Device.F.IS_ACTIVE: True,
                Device.F.UPDATED_AT: now,
                Device.F.UPDATED_BY: user_ctx_identity,
            }
            if campaign_tracking:
                key = f"{Device.F.EXTRAS}.Campaign{now.strftime('%Y%m%d')}"
                updates[key] = campaign_tracking.model_dump()

            await collection.update_one(
                {Device.F.ID: parent_id},
                {
                    "$set": {
                        Device.F.IS_ACTIVE: True,
                        Device.F.UPDATED_AT: now,
                        Device.F.UPDATED_BY: user_ctx_identity,
                    },
                    "$push": {Device.F.APP_INSTALL_TIMESTAMPS: now},
                },
            )
            return parent_id

        # Create new device with user/login context
        _LOGGER.debug(f"Creating new device with parent: {parent_id}")
        device = Device(
            _id=ObjectId(),
            type_id=type.value,
            parent_id=parent_id,
            identifier=identifier,
            user_id=ObjectId(user_id) if user_id else None,
            login_id=ObjectId(login_id) if login_id else None,
            brand=brand,
            model=model,
            created_at=now,
            created_by=user_ctx_identity,
        )

        # Set platform-specific advertising ID
        if advertising_id and type == DeviceType.ANDROID:
            device.android_advertising_id = advertising_id
        elif advertising_id and type == DeviceType.IOS:
            device.ios_advertising_id = advertising_id

        device.campaign = CampaignTracking.from_model(campaign)
        device.request_environment = RequestEnvironment.from_context(self._request_ctx)
        await self._device_repo.insert_async(device)

        # Deactivate the parent device if applicable
        if parent_id and (user_id or login_id):
            _LOGGER.debug(f"Deactivating parent device: {parent_id}")
            await collection.update_one(
                {Device.F.ID: parent_id},
                {
                    "$set": {
                        Device.F.IS_ACTIVE: False,
                        Device.F.UPDATED_AT: now,
                        Device.F.UPDATED_BY: user_ctx_identity,
                    }
                },
            )

        return device.id

    async def update_async(
        self,
        id: UniqueId,
        fcm_token: Optional[str] = None,
        advertising_id: Optional[str] = None,
        campaign: Optional[CampaignTrackingModel] = None,
    ) -> None:
        """
        Update device information with hierarchy propagation.

        Updates target device and propagates changes to parent and related devices
        with the same identifier for consistent state across device hierarchy.
        """
        if not (fcm_token or advertising_id or campaign):
            _LOGGER.debug(f"No updates provided for device ID: {id}")
            return

        _LOGGER.debug(f"Updating device ID: {id}")

        device_id = ObjectId(id)
        collection = self._device_repo.get_async_collection()
        device_doc = await collection.find_one(
            {
                Device.F.ID: device_id,
                Device.F.DELETED: False,
            },
            {
                Device.F.ID: 1,
                Device.F.TYPE_ID: 1,
                Device.F.IDENTIFIER: 1,
                Device.F.PARENT_ID: 1,
                Device.F.CAMPAIGN: 1,
            },
        )

        if not device_doc or not isinstance(device_doc, dict):
            _LOGGER.debug(f"No device found for ID: {id}")
            return

        if not (identifier := str(device_doc.get(Device.F.IDENTIFIER))):
            _LOGGER.debug(f"No identifier found for device ID: {id}")
            raise ValueError(f"No identifier found for device ID: {id}")

        now = datetime_now()
        user_ctx_identity = (
            ObjectId(self._user_ctx.identity)
            if self._user_ctx.is_authenticated
            else ObjectId(UserContext.guest_context().identity)
        )

        update_fields = {
            Device.F.UPDATED_AT: now,
            Device.F.UPDATED_BY: user_ctx_identity,
        }
        push_fields = {}
        if fcm_token:
            _LOGGER.debug(f"Updating FCM token for device ID: {id}")
            update_fields[Device.F.FCM_TOKEN] = fcm_token
            push_fields[Device.F.TOKEN_UPDATE_TIMESTAMPS] = now

        if advertising_id:
            type_id = device_doc.get(Device.F.TYPE_ID)
            _LOGGER.debug(
                f"Updating advertising ID for device ID: {id} | Type ID: {type_id}"
            )
            if type_id == DeviceType.ANDROID.value:
                update_fields[Device.F.ANDROID_ADVERTISING_ID] = advertising_id
            elif type_id == DeviceType.IOS.value:
                update_fields[Device.F.IOS_ADVERTISING_ID] = advertising_id

        updates = {"$set": update_fields}
        if push_fields:
            updates["$push"] = push_fields

        updates_copy = updates.copy()
        operations: List[Union[UpdateMany, UpdateOne]] = []

        parent_device_id = device_doc.get(Device.F.PARENT_ID)
        parent_device_id = ObjectId(parent_device_id) if parent_device_id else None
        if parent_device_id:
            operations.append(
                UpdateOne(
                    {
                        Device.F.ID: parent_device_id,
                        Device.F.DELETED: False,
                    },
                    updates_copy,
                )
            )

        operations.append(
            UpdateMany(
                {
                    Device.F.DELETED: False,
                    Device.F.PARENT_ID: None,
                    Device.F.IS_ACTIVE: True,
                    Device.F.IDENTIFIER: identifier,
                    Device.F.ID: {"$ne": device_id},
                },
                updates_copy,
            )
        )

        if campaign_tracking := CampaignTracking.from_model(campaign):
            _LOGGER.debug(f"Updating campaign tracking for device ID: {id}")
            campaign_data = campaign_tracking.model_dump()
            if parent_device_id:
                operations.append(
                    UpdateOne(
                        {
                            Device.F.ID: parent_device_id,
                            Device.F.CAMPAIGN: {"$exists": False},
                        },
                        {
                            "$set": {
                                Device.F.CAMPAIGN: campaign_data,
                                Device.F.UPDATED_AT: now,
                                Device.F.UPDATED_BY: user_ctx_identity,
                            }
                        },
                    )
                )

            campaign_key = (
                f"{Device.F.EXTRAS}.Campaign{now.strftime('%Y%m%d')}"
                if campaign_tracking and device_doc.get(Device.F.CAMPAIGN)
                else Device.F.CAMPAIGN
            )
            updates["$set"][campaign_key] = campaign_data

        operations.append(
            UpdateOne(
                {Device.F.ID: device_id},
                updates,
            )
        )
        _LOGGER.debug(f"Executing {len(operations)} bulk operations for device update")
        await collection.bulk_write(operations)

    async def remove_async(self, id: UniqueId) -> UniqueId:
        """
        Deactivate device and reactivate parent in hierarchy.

        Deactivates the target device and reactivates its parent device
        to maintain proper device hierarchy state.
        """
        _LOGGER.debug(f"Removing device ID: {id}")

        device_id = ObjectId(id)
        collection = self._device_repo.get_async_collection()
        device_doc = await collection.find_one(
            {
                Device.F.ID: device_id,
                Device.F.DELETED: False,
            },
            {Device.F.ID: 1, Device.F.PARENT_ID: 1},
        )

        if not device_doc or not isinstance(device_doc, dict):
            _LOGGER.debug(f"No device found for ID: {id}")
            raise ValueError(f"No device found for ID: {id}")

        parent_device_id = device_doc.get(Device.F.PARENT_ID)
        parent_device_id = ObjectId(parent_device_id) if parent_device_id else None
        if not parent_device_id:
            _LOGGER.debug(f"No parent device to reactivate for device ID: {id}")
            return device_id

        _LOGGER.debug(
            f"Deactivating device {id} and reactivating parent {parent_device_id}"
        )

        now = datetime_now()
        user_ctx_identity = (
            ObjectId(self._user_ctx.identity)
            if self._user_ctx.is_authenticated
            else ObjectId(UserContext.guest_context().identity)
        )
        operations: List[UpdateOne] = [
            UpdateOne(
                {Device.F.ID: device_id},
                {
                    "$set": {
                        Device.F.IS_ACTIVE: False,
                        Device.F.UPDATED_AT: now,
                        Device.F.UPDATED_BY: user_ctx_identity,
                    }
                },
            ),
            UpdateOne(
                {
                    Device.F.ID: parent_device_id,
                },
                {
                    "$set": {
                        Device.F.IS_ACTIVE: True,
                        Device.F.UPDATED_AT: now,
                        Device.F.UPDATED_BY: user_ctx_identity,
                    }
                },
            ),
        ]

        await collection.bulk_write(operations)
        return parent_device_id

    # endregion
