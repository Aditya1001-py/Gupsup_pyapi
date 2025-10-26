from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from ....schemas.responses import PaginatedResponse, ApiErrorResponses
from .queries_handler import PaginatedQuery, PaginatedQueryHandler, PaginatedItem


router = APIRouter(prefix="/posters", tags=["Posters"])


@router.get("/", deprecated=True)
@router.get(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def paginated_async(
    filters: PaginatedQuery = Query(...), container: Container = Depends(get_container)
) -> PaginatedResponse[PaginatedItem]:
    """
    Retrieves a paginated list of posters.

    This endpoint returns a list of posters based on optional pagination and filtering
    query parameters. It can be used to display poster templates, user-generated designs,
    or categorized artwork depending on the implementation.

    Responses:
      - 200: Successfully returns a paginated list of posters.
      - 400: Failed to retrieve posters due to bad request or business logic issues.
      - 422: Query parameter validation failed.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Supports pagination and filtering via query parameters.
    """
    handler = resolve(PaginatedQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
