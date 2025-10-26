from fastapi import APIRouter, Body, Depends, HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.fastapi import authorize, get_container
from ....dependencies.container import resolve, Container
from ....schemas.responses import MessageResponse, MediaTypes, ApiErrorResponses
from .commands_handler import AddFFMpegLogCommand, AddFFMpegLogCommandHandler


router = APIRouter(prefix="/loggings", tags=["Loggings"])


@router.post(
    path="/ffmpeg-error",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def add_ffmpeg_error_async(
    command: AddFFMpegLogCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> MessageResponse:
    """
    Logs an FFmpeg processing error with contextual metadata.

    This endpoint is used to record an FFmpeg error or crash log, along with the user ID,
    environment, and optional associations like poster ID, category ID, or (state ID + party ID).

    Input must satisfy one of:
      - Provide a `categoryId`, OR
      - Provide both `stateId` and `partyId` (but not both together with `categoryId`).

    Returns:
      - 200: Log recorded successfully.
      - 400: Failed to record log due to business rule violations.
      - 401: Unauthorized access - user is not authenticated.
      - 422: Validation error in input data.
      - 500: Internal server error during log processing.

    Security:
      - Requires an authenticated and authorized user session.
    """
    handler = resolve(AddFFMpegLogCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)
