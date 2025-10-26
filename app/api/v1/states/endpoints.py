from typing import List
from fastapi import APIRouter, Depends, HTTPException, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....schemas.responses import ApiErrorResponses
from ....dependencies.fastapi import get_container
from ....dependencies.container import resolve, Container
from .queries_handler import (
    StatesQuery,
    StateListResponse,
    StatesQueryHandler,
    StateDistrictsQuery,
    StateDistrictListItem,
    StateDistrictsQueryHandler,
    StatePartiesQuery,
    StatePartyListItem,
    StatePartiesQueryHandler,
)

router = APIRouter(prefix="/states", tags=["States"])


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
    filters: StatesQuery = Depends(),
    container: Container = Depends(get_container),
) -> StateListResponse:
    """
    Retrieves a list of states.

    This endpoint returns a list of states based on optional filters provided via query parameters.
    It is typically used to populate dropdowns or filter options in forms or selection menus.

    Responses:
      - 200: Successfully returns the list of states.
      - 400: Failed to retrieve states due to invalid request or processing errors.
      - 422: Validation failed for one or more query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - Query parameters are used for filtering results if needed.
    """

    handler = resolve(StatesQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.get(
    path="/{id}/districts",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def districts_async(
    filters: StateDistrictsQuery = Depends(),
    container: Container = Depends(get_container),
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="State ID must be exactly 24 characters long.",
    ),
) -> List[StateDistrictListItem]:
    """
    Retrieves a list of districts for a given state.

    This endpoint returns all districts associated with the specified state ID.
    The state ID must be exactly 24 characters long. Optional query parameters may be
    provided to refine the result.

    Path Parameters:
      - id (str): The unique identifier of the state (24-character ID).

    Responses:
      - 200: Successfully returns the list of districts for the given state.
      - 400: Failed to retrieve districts due to request or logical issues.
      - 422: Validation error in path or query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - State ID is required in the path.
      - Optional filters may be passed as query parameters.
    """

    filters.id = id
    handler = resolve(StateDistrictsQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.get(
    path="/{id}/parties",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
)
async def parties_async(
    filters: StatePartiesQuery = Depends(),
    container: Container = Depends(get_container),
    id: str = Path(
        ...,
        min_length=24,
        max_length=24,
        description="State ID must be exactly 24 characters long.",
    ),
) -> List[StatePartyListItem]:
    """
    Retrieves a list of parties for a given state.

    This endpoint returns all political parties associated with the specified state ID.
    The state ID must be exactly 24 characters long. Additional query parameters may be used
    to filter the results if supported.

    Path Parameters:
      - id (str): The unique identifier of the state (24-character ID).

    Responses:
      - 200: Successfully returns the list of parties for the given state.
      - 400: Failed to retrieve parties due to invalid request or logic errors.
      - 422: Validation error in path or query parameters.
      - 500: An unexpected internal server error occurred.

    Dependencies:
      - State ID is required in the path.
      - Optional filters may be passed as query parameters.
    """

    filters.id = id
    handler = resolve(StatePartiesQueryHandler, container)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
