from fastapi import APIRouter, Depends
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....container import Container, get_container, resolve
from ....schemas.responses import ApiErrorResponses
from .configurations import (
    ConfigurationQuery,
    ConfigurationResponse,
    ConfigurationQueryHandler,
)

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
    Retrieve application configuration settings.

    This endpoint provides essential configuration data required by the mobile/web application,
    including feature flags, app behavior settings, environment-specific configurations,
    API endpoints, supported features, and client-side display preferences.

    Query Parameters:
      - Defined in `ConfigurationQuery`, including platform type, app version, and environment.

    Responses:
      - 200 OK: Application configuration successfully retrieved.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(ConfigurationQueryHandler, container)
    return await handler.handle(filters)
