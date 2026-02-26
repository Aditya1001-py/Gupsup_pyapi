from typing import Any, Coroutine

from fastapi import APIRouter, Body, Depends, Path
from fastapi import APIRouter, Body, Depends, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_401_UNAUTHORIZED,
)

from app.api.v1.users.get_paginated import PaginatedUserItem
from app.schemas.responses import PaginatedTokenResponse

from .filters import UserFiltersQuery, UserFiltersResponse, UserFiltersQueryHandler
from .get_paginated import (
    PaginatedUsersCommand,
    PaginatedUserItem,
    PaginatedUsersCommandHandler,
)
from .get_profile import (
    UserProfileQuery,
    UserProfileResponse,
    UserProfileQueryHandler,
)
from .me import MeQuery, MeQueryResponse, MeQueryHandler
from .profile_dp import ProfileDpCommand, ProfileDpResponse, ProfileDpCommandHandler
from .update import UpdateUserCommand, UpdateUserCommandHandler, MessageResponse
from ....container import Container, get_container, resolve, authorize
from ....core.base import UniqueId
from ....schemas.context import UserContext
from ....schemas.responses import ApiErrorResponses, MediaTypes, PaginatedResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    path="/me",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def me_async(
    filters: MeQuery = Depends(),
    container: Container = Depends(get_container),
) -> MeQueryResponse:
    """
    Retrieve current authenticated user profile and associated data.

    This endpoint returns comprehensive user profile information including personal details,
    premium subscription status, and signup stage.

    Query Parameters:
      - Defined in `MeQuery`, including optional cache bypass and TTL settings.

    Responses:
      - 200 OK: User profile successfully retrieved with complete data.
      - 400 Bad Request: User not found or inactive with the given identifier.
      - 401 Unauthorized: Authentication token is missing or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - Authorization is required to access this endpoint.
    """

    filters.id = resolve(UserContext, container).id
    handler = resolve(MeQueryHandler, container)
    return await handler.handle(filters)


@router.patch(
    path="/me",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def modify_me_async(
    command: UpdateUserCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> MessageResponse:
    """
    Update current authenticated user profile information.

    This endpoint allows authenticated users to update their profile details including
    display name and preferred language settings.

    Request Body:
      - Defined in `UpdateUserCommand`, including name and language_id fields.

    Responses:
      - 200 OK: User profile successfully updated with confirmation message.
      - 404 Not Found: Preferred language not found or inactive.
      - 401 Unauthorized: Authentication token is missing or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    handler = resolve(UpdateUserCommandHandler, container)
    return await handler.handle(command)


@router.post(
    path="/me/profile-dp",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def profile_dp_async(
    container: Container = Depends(get_container),
    command: ProfileDpCommand = Body(..., media_type=MediaTypes.JSON),
) -> ProfileDpResponse:
    """
    Upload or update the authenticated user's profile display picture.

    This endpoint allows authenticated users to upload a new profile picture or replace
    an existing one. The image is validated, converted to WebP format for optimization,
    uploaded to CDN, and stored as a user extended attribute with references maintained
    for the active profile picture.

    Request Body:
      - Defined in `ProfileDpCommand`, including MIME type and base64-encoded image data.

    Responses:
      - 200 OK: Profile picture successfully uploaded with CDN URL and attribute ID.
      - 400 Bad Request: Invalid image data, unsupported MIME type, or size exceeds limit.
      - 401 Unauthorized: Authentication token is missing or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: CDN upload failed or unexpected error occurred.

    Dependencies:
      - Authorization is required to access this endpoint.
    """

    handler = resolve(ProfileDpCommandHandler, container)
    return await handler.handle(command)


@router.get(
    path="/filters",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def user_filters_async(
    filters: UserFiltersQuery = Depends(),
    container: Container = Depends(get_container),
) -> UserFiltersResponse:
    """
    Retrieve user filter metadata.

    This endpoint provides filter options required to render the user filters UI,
    including supported languages and user tags. The data is optimized using
    database projections to fetch only required fields and cached for 24 hours
    for improved performance.

    Query Parameters:
      - Defined in UserFiltersQuery, including optional bypass_cache flag.

    Responses:
      - 200 OK: Filter metadata successfully retrieved.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(UserFiltersQueryHandler, container)
    return await handler.handle(filters)


@router.post(
    path="/paginated",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def get_paginated_users_async(
    command: PaginatedUsersCommand = Body(..., media_type=MediaTypes.JSON),
    container: Container = Depends(get_container),
) -> PaginatedTokenResponse[PaginatedUserItem]:
    """
    Retrieve paginated list of online users.

    This endpoint provides a paginated list of online users (non-experts) with support
    for filtering by language and tags, sorting by rating or last seen time. The data
    is optimized using cursor-based pagination and cached for 60 seconds for improved
    performance.

    Request Body:
      - Defined in `PaginatedUsersCommand`, including filtering and sorting options.

    Responses:
      - 200 OK: Users successfully retrieved with pagination metadata.
      - 400 Bad Request: Request was malformed or invalid.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    handler = resolve(PaginatedUsersCommandHandler, container)
    return await handler.handle(command)


@router.get(
    path="/avtars",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)

async def get_profile_async(
    id: UniqueId = Path(
        ...,
        description="Unique identifier for the user to retrieve",
    ),
    filters: UserProfileQuery = Depends(),
    container: Container = Depends(get_container),
) -> UserProfileResponse:
    """
    Retrieve detailed profile information for a specific user.

    This endpoint fetches comprehensive profile details for a user by their unique
    identifier, including personal information, availability status, languages,
    tags, and profile picture. The response is cached for 120 seconds for optimal
    performance.

    Path Parameters:
      - Defined in path parameter id (UniqueId).

    Query Parameters:
      - Defined in UserProfileQuery, including optional bypass_cache flag.

    Responses:
      - 200 OK: User profile successfully retrieved.
      - 400 Bad Request: Request was malformed or id is invalid.
      - 404 Not Found: User not found, inactive, or deleted.
      - 422 Unprocessable Entity: Validation failed for input parameters.
      - 500 Internal Server Error: Unexpected error occurred during processing.

    Dependencies:
      - No authentication required for this endpoint.
    """

    filters.id = id
    handler = resolve(UserProfileQueryHandler, container)
    return await handler.handle(filters)
