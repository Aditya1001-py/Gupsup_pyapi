from fastapi import APIRouter, Depends, HTTPException, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from .queries_handler import GetByIdQuery, ByIdResponse, GetByIdQueryHandler

router = APIRouter(prefix="/parties", tags=["Parties"])


@router.get(
    path="/{id}",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def get_by_id_async(
    filters: GetByIdQuery = Depends(),
    container: Container = Depends(get_container),
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="Unique identifier of the item to be retrieved.",
    ),
) -> ByIdResponse:
    """
    Retrieve item details by unique ID.

    This endpoint fetches the complete details of an item using its unique identifier.
    It also supports optional query filters such as `state_id`, `bypass_cache`, or `cache_key`.

    Path Parameters:
      - id (str): The unique identifier of the item (24 characters long).

    Query Parameters:
      - stateId (str, optional): State-level filter to narrow down results.
      - bypassCache (bool, optional): If true, skips cache and returns fresh data.

    Responses:
      - 200 OK: Item details returned successfully.
      - 400 Bad Request: Invalid ID or query caused a failure.
      - 422 Unprocessable Entity: Input validation failed.
      - 500 Internal Server Error: Unexpected backend error.
    """
    filters.id = id
    handler = resolve(GetByIdQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
