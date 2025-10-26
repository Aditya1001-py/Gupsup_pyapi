from fastapi import APIRouter, Body, Depends
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.container import Container, resolve
from ....dependencies.fastapi import authorize, get_container
from ....schemas.responses import ApiErrorResponses, MediaTypes, PaginatedResponse
from ....core.permissions import Permissions

from .get_paginated import (
    PaginatedPostersCommand,
    PaginatedPosterItem,
    PaginatedPostersCommandHandler,
)

router = APIRouter(prefix="/posters", tags=["Posters"])


@router.post(
    path="/paginated",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_403_FORBIDDEN: ApiErrorResponses.FORBIDDEN,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize(Permissions.ADMIN_ACCESS))],
)
async def paginated_async(
    command: PaginatedPostersCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> PaginatedResponse[PaginatedPosterItem]:
    """
    Retrieve paginated posters.

    This endpoint returns a paginated list of posters based on the provided
    filters, sorting, and pagination options. It supports pinned posters,
    cursor-based pagination, and filtering by state, language, activity status,
    and publish/creation date ranges.

    Responses:
      - 200: Successfully retrieved paginated posters.
      - 400: Bad request (invalid input).
      - 401: Unauthorized (authentication failed or missing).
      - 500: Internal server error.

    Dependencies:
      - Authorization with `ADMIN_ACCESS` permission is required.
    """
    handler = resolve(PaginatedPostersCommandHandler, container)
    return await handler.handle(command)
