from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from .queries_handler import (
    TemplateListQuery,
    TemplateListItem,
    TemplateListQueryHandler,
)

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.get("/", deprecated=True)
@router.get(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def list_async(
    filters: TemplateListQuery = Query(...),
    container: Container = Depends(get_container),
) -> List[TemplateListItem]:
    """
    Retrieves a list of template items.

    This endpoint returns template items based on query parameters such as category,
    status, or other supported filters. It is commonly used for listing available
    templates in admin panels, user libraries, or public galleries.

    Responses:
      - 200: Successfully returns the list of template items.
      - 400: Failed to retrieve templates due to request or business logic issues.
      - 422: Validation failed for one or more query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Query parameters are used to filter template results.
    """
    handler = resolve(TemplateListQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
