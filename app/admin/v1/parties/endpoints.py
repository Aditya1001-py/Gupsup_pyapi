from typing import List
from fastapi import APIRouter, Depends, Query
from starlette.status import (
  HTTP_400_BAD_REQUEST,
  HTTP_401_UNAUTHORIZED,
  HTTP_403_FORBIDDEN,
  HTTP_422_UNPROCESSABLE_CONTENT,
  HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.container import Container, resolve
from ....dependencies.fastapi import authorize, get_container
from ....schemas.responses import ApiErrorResponses
from ....core.permissions import Permissions
from .get_list import (
  ListQuery,
  ListItem,
  ListQueryHandler,
)

router = APIRouter(prefix="/parties", tags=["Political Parties"])


@router.get(
  path="/list",
  responses={
    HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
    HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
    HTTP_403_FORBIDDEN: ApiErrorResponses.FORBIDDEN,
    HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
    HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
  },
  dependencies=[Depends(authorize(Permissions.ADMIN_ACCESS))],
)
async def list_async(
  filters: ListQuery = Query(...),
  container: Container = Depends(get_container),
) -> List[ListItem]:
  """
  Retrieve a list of political parties.

  This endpoint returns a list of political parties based on the provided filters.
  You can filter by party IDs, choose which fields to include (short name,
  logo URL, state IDs, active status), and apply pagination with `skip` and `limit`.

  Flags:
    - `skipEmptyStates`: If true, exclude parties that have no associated state IDs.

  Responses:
    - 200: Successfully retrieved list of political parties.
    - 400: Bad request (invalid input).
    - 401: Unauthorized (authentication failed or missing).
    - 403: Forbidden (missing required permissions).
    - 422: Validation error (invalid query parameters).
    - 500: Internal server error.

  Dependencies:
    - Authorization with `ADMIN_ACCESS` permission is required.
  """
  handler = resolve(ListQueryHandler, container)
  return await handler.handle(filters)
