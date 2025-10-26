from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.fastapi import get_container
from ....dependencies.container import Container, resolve
from ....dtos.contexts import RequestContext
from ....schemas.responses import PaginatedResponse, ApiErrorResponses
from .queries_handler import (
    PaginatedByTokenQuery,
    PaginatedByTokenQueryHandler,
    PaginatedItem,
)


router = APIRouter(prefix="/posters", tags=["Posters"])


@router.get(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def paginated_async(
    filters: PaginatedByTokenQuery = Query(...),
    container: Container = Depends(get_container),
) -> PaginatedResponse[PaginatedItem]:
    """
    Retrieves a paginated list of posters based on token-based pagination and query filters.

    This endpoint allows clients to fetch posters by providing either a combination of party ID and state ID,
    or a list of category IDs. It supports pagination using a token mechanism, with optional caching for performance.
    The response includes poster details along with pagination metadata like next and previous page tokens.

    Responses:
      - 200: Posters successfully retrieved in a paginated format.
      - 400: Invalid input or missing required filters (party/state or category).
      - 422: Validation errors in the query parameters.
      - 500: Internal server error while processing the request.
    """
    if lang_id := resolve(RequestContext, container).language_id:
        filters.language_id = lang_id
    handler = resolve(PaginatedByTokenQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
