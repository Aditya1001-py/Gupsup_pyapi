from typing import List
from fastapi import APIRouter, Depends
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from ....dependencies.fastapi import get_container, get_language_id
from ....dependencies.container import Container, resolve
from .queries_handler import (
    CategoryItem,
    CategoriesQuery,
    CategoriesQueryHandler
)

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def categories_async(
    filters: CategoriesQuery = Depends(),
    container: Container = Depends(get_container),
    language_id: str = Depends(get_language_id),
) -> List[CategoryItem]:
    """
    Retrieves a list of categories.

    This endpoint returns a list of categories based on query parameters.
    It supports language-specific filtering and other optional filters
    provided through the request query.

    Responses:
      - 200: Successfully returns the list of categories.
      - 400: Failed to fetch categories due to bad request or business logic errors.
      - 422: Validation failed for the provided query parameters.
      - 500: An unexpected server error occurred.

    Dependencies:
      - Language ID is inferred from the request.
      - Optional filters are accepted via query parameters.
    """

    filters.language_id = language_id

    handler = resolve(CategoriesQueryHandler, container)
    return await handler.handle(filters)