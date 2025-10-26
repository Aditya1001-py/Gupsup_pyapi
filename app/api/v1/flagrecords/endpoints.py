from fastapi import APIRouter, Body, Depends, HTTPException
from starlette.status import (
    HTTP_200_OK,
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.container import Container, resolve
from ....dependencies.fastapi import get_container, authorize
from ....schemas.responses import ApiErrorResponses, MediaTypes
from .commands_handler import (
    AddFlagRecordResponse,
    AddFlagRecordCommandHandler,
    AddFlagRecordCommand,
)

router = APIRouter(prefix="/flagrecords", tags=["Flag Records"])


@router.post(
    path="",
    status_code=HTTP_200_OK,
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def add_async(
    command: AddFlagRecordCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> AddFlagRecordResponse:
    """
    Creates a new flag record case.

    This endpoint processes a flag report request and creates a case entry.
    Upon success, it returns a unique case ID and a confirmation message.

    Responses:
      - 200: Case created successfully.
      - 400: Failed to create case due to validation or business rule failure.
      - 422: Input validation error.
      - 500: Internal server error.

    Dependencies:
      - Requires authorized access.
      - Accepts JSON input with flag record details.
    """
    handler = resolve(AddFlagRecordCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
