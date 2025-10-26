from typing import List
from fastapi import APIRouter, Depends, HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from .queries import LanguagesQuery
from .responses import LanguageItem
from .queries_handler import LanguagesQueryHandler
from ....dependencies.fastapi import get_container
from ....dependencies.container import Container, resolve

router = APIRouter(prefix="/languages", tags=["Languages"])


@router.get(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def languages_async(
    filters: LanguagesQuery = Depends(),
    container: Container = Depends(get_container),
) -> List[LanguageItem]:
    """
    Retrieves a list of available languages.

    This endpoint returns a list of languages based on optional query parameters.
    It is typically used to populate language selection menus or support multilingual features.

    Responses:
      - 200: Successfully returns the list of available languages.
      - 400: Failed to retrieve languages due to request issues or business logic errors.
      - 422: Validation error in the provided query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Optional filters are accepted via query parameters.
    """
    handler = resolve(LanguagesQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
