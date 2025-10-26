from typing import List
from fastapi import APIRouter, Depends
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.container import Container, resolve
from ....dependencies.fastapi import authorize, get_container, get_permissions
from ....schemas.responses import ApiErrorResponses
from ....dtos.contexts import UserContext
from ....core.permissions import Permissions

from .queries.me import MeQuery, MeResponse, MeQueryHandler

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    path="/permissions",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize(Permissions.ADMIN_ACCESS))],
)
async def permissions_async(
    permissions: List[str] = Depends(get_permissions),
) -> List[str]:
    """
    Retrieves the authenticated user's permission scopes.

    This endpoint returns the list of permission scopes associated with the currently authenticated user.
    It is protected and requires the user to have the `ADMIN_ACCESS` permission.

    Returns:
        List[str]: A list of permission scopes granted to the authenticated user.

    Responses:
        - 200: Successfully retrieved the user's permissions.
        - 400: Bad request (e.g., invalid input).
        - 401: Unauthorized access (authentication failed).
        - 500: Internal server error.

    Dependencies:
        - Authorization with ADMIN_ACCESS is required to access this endpoint.
    """
    return permissions


@router.get(
    path="/me",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize(Permissions.ADMIN_ACCESS))],
)
async def me_async(
    container: Container = Depends(get_container),
) -> MeResponse:
    """
    Retrieves the authenticated user's profile information.

    This endpoint returns details about the currently authenticated user, including:
      - Basic personal information (name, contact details, email, creation date)
      - Profile display picture (if available)
      - Roles assigned to the user along with claim counts
      - Dashboard configuration and theme preferences

    Responses:
      - **200**: User profile data successfully retrieved.
      - **400**: Invalid request or query parameters.
      - **401**: Unauthorized access — authentication or permission failure.
      - **500**: Internal server error during processing.

    Dependencies:
      - Requires valid authentication.
      - User must have the `ADMIN_ACCESS` permission.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(MeQueryHandler, container)
    query = MeQuery()
    query.id = user_ctx.identity
    return await handler.handle(query)
