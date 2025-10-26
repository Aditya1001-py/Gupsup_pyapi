from fastapi import APIRouter, Body, Depends, HTTPException, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from ....schemas.responses import MessageResponse, MediaTypes, ApiErrorResponses
from .commands import AddDeviceCommand, ModifyDeviceCommand, ByIdCommand
from .responses import AddDeviceResponse, RemoveDeviceResponse
from .commands_handler import (
    AddDeviceCommandHandler,
    ModifyDeviceCommandHandler,
    RemoveDeviceCommandHandler,
)


router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post("/", deprecated=True)
@router.post(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def add_device_async(
    command: AddDeviceCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> AddDeviceResponse:
    """
    Adds a new device entry.

    This endpoint registers a new device using the information provided in the request body.
    It validates the input and returns a response containing device-specific information upon success.

    Responses:
      - 200: Device added successfully.
      - 400: Failed to add device due to business logic errors or invalid request.
      - 422: Validation error in the input data.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Accepts a JSON payload containing device details.
    """
    handler = resolve(AddDeviceCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.patch(
    path="/{id}",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def modify_device_async(
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="Unique identifier for the device to be modified",
    ),
    command: ModifyDeviceCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> MessageResponse:
    """
    Modifies an existing device by its unique identifier.

    This endpoint updates the details of an existing device using the provided ID and request body.
    It supports partial or full updates depending on the schema definition. The device ID must be
    exactly 24 characters long.

    Path Parameters:
      - id (str): The unique identifier of the device to be modified (24 characters).

    Responses:
      - 200: Device was successfully updated.
      - 400: Failed to update the device due to invalid input or business logic error.
      - 422: Validation failed for input data or path parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Device ID is required in the path.
      - Accepts a JSON payload for the updated device data.
    """

    command.id = id
    handler = resolve(ModifyDeviceCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.post(
    path="/{id}/remove",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def remove_device_async(
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="Unique identifier for the device to be modified",
    ),
    container: Container = Depends(get_container),
) -> RemoveDeviceResponse:
    """
    Removes a device by its unique identifier.

    This endpoint deletes or deactivates a device using the provided device ID.
    The device ID must be exactly 24 characters long. It returns a confirmation response
    upon successful removal.

    Path Parameters:
      - id (str): The unique identifier of the device to be removed (24 characters).

    Responses:
      - 200: Device was successfully removed.
      - 400: Failed to remove the device due to invalid request or logical error.
      - 422: Validation failed for the path parameter.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Device ID is required in the path.
    """

    command = ByIdCommand()
    command.id = id
    handler = resolve(RemoveDeviceCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
