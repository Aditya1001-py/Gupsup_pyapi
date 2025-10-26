from fastapi import APIRouter, Body, Depends, HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....dependencies.container import resolve, Container
from ....dependencies.fastapi import get_container, authorize
from ....schemas.responses import MediaTypes, ApiErrorResponses
from .commands_handler import (
    ValidateCartCommand,
    ValidateCartResponse,
    ValidateCartCommandHandler,
)

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.post(
    path="/validate",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def validate_cart_async(
    container: Container = Depends(get_container),
    command: ValidateCartCommand = Body(..., media_type=MediaTypes.JSON),
) -> ValidateCartResponse:
    """
    Validates the contents of a cart based on the provided data.

    This endpoint allows an authenticated user to validate their cart for consistency,
    pricing, availability, and other applicable business rules. It ensures that the cart
    is in a valid state before proceeding with checkout or further actions.

    Responses:
      - 200: The cart was successfully validated. Response contains validation results.
      - 400: Validation failed due to business rule violations or incorrect input.
      - 422: One or more fields in the request body failed validation.
      - 500: An unexpected server error occurred during processing.

    Authorization:
      - This endpoint requires the user to be authenticated.
    """

    handler = resolve(ValidateCartCommandHandler, container)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
