from fastapi import APIRouter, Body, Depends, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.base import UniqueId
from ....container import Container, get_container, resolve
from ....schemas.responses import ApiErrorResponses, MediaTypes
from .add import (
    AddDeviceCommand,
    AddDeviceResponse,
    AddDeviceCommandHandler,
)
from .update import (
    ModifyDeviceCommand,
    ModifyDeviceResponse,
    ModifyDeviceCommandHandler,
)
from .remove import (
    RemoveDeviceCommand,
    RemoveDeviceResponse,
    RemoveDeviceCommandHandler,
)

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def add_async(
    command: AddDeviceCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> AddDeviceResponse:
    """
    Register a new device for the authenticated user.

    This endpoint registers a new device with device details, platform information, and optional
    campaign tracking data. It supports hierarchical device management and links the device
    to the current user session.

    Request Body:
      - Defined in `AddDeviceCommand`, including device identifier, brand, model, advertising ID, and campaign data.

    Responses:
      - 200 OK: Device successfully registered with unique device ID.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(AddDeviceCommandHandler, container)
    return await handler.handle(command)


@router.patch(
    path="/{id}",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def modify_async(
    id: UniqueId = Path(
        ...,
        description="Unique identifier for the device to be modified",
    ),
    command: ModifyDeviceCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> ModifyDeviceResponse:
    """
    Update an existing device's details and tracking information.

    This endpoint allows modification of device properties such as FCM token for push notifications,
    advertising ID for campaign tracking, and campaign attribution data. Updates are applied to the
    specified device while maintaining hierarchical relationships.

    Path Parameters:
      - id (str): 24-character MongoDB ObjectId of the device to modify.

    Request Body:
      - Defined in `ModifyDeviceCommand`, including optional FCM token, advertising ID, and campaign data.

    Responses:
      - 200 OK: Device successfully updated with confirmation message.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    command.id = UniqueId(id)
    handler = resolve(ModifyDeviceCommandHandler, container)
    return await handler.handle(command)


@router.post(
    path="/{id}/remove",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def remove_async(
    id: UniqueId = Path(
        ...,
        description="Unique identifier for the device to be removed.",
    ),
    command: RemoveDeviceCommand = Depends(),
    container: Container = Depends(get_container),
) -> RemoveDeviceResponse:
    """
    Remove a registered device from the user's account.

    This endpoint deregisters a device from the system, removing it from the user's device list
    and clearing associated tokens and tracking data. The operation maintains hierarchical
    consistency by properly handling parent-child device relationships.

    Path Parameters:
      - id (str): 24-character MongoDB ObjectId of the device to remove.

    Responses:
      - 200 OK: Device successfully removed with device ID confirmation.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """
    command.id = UniqueId(id)
    handler = resolve(RemoveDeviceCommandHandler, container)
    return await handler.handle(command)
