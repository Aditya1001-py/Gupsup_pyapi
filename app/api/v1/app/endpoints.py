from fastapi import APIRouter, Depends, HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from .queries import ConfigurationQuery
from .responses import ConfigurationResponse
from .queries_handler import ConfigurationQueryHandler

from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container

router = APIRouter(prefix="/app", tags=["App"])


@router.get(
    path="/configurations",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def configurations_async(
    filters: ConfigurationQuery = Depends(),
    container: Container = Depends(get_container),
) -> ConfigurationResponse:
    """
    Retrieves configuration settings based on provided query parameters.

    This endpoint returns configuration data filtered by optional query parameters.
    It is commonly used to fetch system or application-level configurations relevant
    to the client context.

    Responses:
      - 200: Successfully returns the configuration data.
      - 400: Failed to retrieve configurations due to business logic or invalid state.
      - 422: Validation error in the provided query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Accepts query parameters via `ConfigurationQuery`.
    """
    handler = resolve(ConfigurationQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
