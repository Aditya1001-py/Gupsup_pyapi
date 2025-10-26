from typing import cast
from fastapi import APIRouter, Body, Depends, HTTPException, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_401_UNAUTHORIZED,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.container import resolve, Container
from ....dependencies.fastapi import get_container, authorize
from ....schemas.responses import MessageResponse, MediaTypes, ApiErrorResponses
from .commands_handler import (
    AddLeaderCommand,
    AddLeaderResponse,
    AddLeaderCommandHandler,
    RemoveLeaderCommand,
    RemoveLeaderCommandHandler,
)

router = APIRouter(prefix="/leaders", tags=["Leaders"])


@router.post("/", deprecated=True)
@router.post(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def add_async(
    command: AddLeaderCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> AddLeaderResponse:
    """
    Adds a new leader.

    This endpoint allows authorized users to add a new leader with relevant details
    such as party, state, images, and activation status. The request must be authenticated
    and pass input validation.

    Responses:
      - 200: Leader added successfully with returned details.
      - 400: Failed to add leader due to invalid data or business logic issues.
      - 401: Unauthorized access. Authentication is required.
      - 422: Input data failed validation.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Authentication is required to access this endpoint.
      - Accepts a JSON payload with leader details.
    """
    handler = resolve(AddLeaderCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.post(
    path="/{id}",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def remove_leader_async(
    container: Container = Depends(get_container),
    command: RemoveLeaderCommand = Body(..., media_type=MediaTypes.JSON),
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="Unique identifier for the leader to be modified",
    ),
) -> MessageResponse:
    """
    Removes a leader by their unique identifier.

    This endpoint allows authorized users to remove a leader using their ID.
    The request must include required state and party details in the request body.
    Authentication is enforced.

    Path Parameters:
      - id (str): The unique identifier of the leader to be removed (24 characters).

    Responses:
      - 200: Leader was successfully removed.
      - 400: Removal failed due to invalid input or business logic issues.
      - 401: Unauthorized access. Authentication is required.
      - 422: Validation failed for input fields.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Requires authentication.
      - Accepts a JSON payload containing state and party information.
    """
    command.id = id
    handler = resolve(RemoveLeaderCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)
