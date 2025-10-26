import sys
import traceback

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.status import (
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_400_BAD_REQUEST,
)
from ..schemas.responses import (
    ErrorResponse,
    ErrorResponseDetail,
    ValidationErrorDetails,
    ValidationErrorItem,
    ValidationErrorResponse,
)
from .logging import get_logger

logger = get_logger(__name__)


def _get_exception_source() -> str:
    """Extracts the source of the last error from the traceback."""
    try:
        tb = traceback.extract_tb(sys.exc_info()[2])
        if not tb:
            return "No traceback available."
        relevant_tb = [frame for frame in tb if "site-packages" not in frame.filename]
        if relevant_tb:
            last_frame = relevant_tb[-1]  # Get the last relevant frame
            return f"File: {last_frame.filename}, Line: {last_frame.lineno}, Function: {last_frame.name}"
        else:
            # If everything is external, fallback to the deepest point
            return f"File: {tb[-1].filename}, Line: {tb[-1].lineno}, Function: {tb[-1].name}"
    except Exception as exc:
        return f"Failed to get source detail: {str(exc)}. Please check traceback extraction logic."


def http_exception_handler(req: Request, exc: HTTPException):
    if isinstance(exc.detail, list):
        description = ", ".join(exc.detail)
    else:
        description = exc.detail or "HTTP Exception occurred"
    error_response = ErrorResponse(
        code=exc.status_code,
        description=description,
        source=_get_exception_source(),
        details=ErrorResponseDetail(method=req.method, url=str(req.url)),
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.model_dump(by_alias=True),
    )


def validation_exception_handler(req: Request, exc: ValidationError):
    errors = []
    for error in exc.errors():
        # Extract the last element in 'loc' safely and convert to string if necessary
        field = error["loc"][-1]
        field_str = str(field) if isinstance(field, (str, int, float)) else "unknown"

        # Create a ValidationErrorItem
        validation_error = ValidationErrorItem(
            field=field_str,  # Ensure field is a string
            location=list(
                map(str, error["loc"])
            ),  # Convert all loc elements to strings
            message=error["msg"],
        )
        errors.append(validation_error)

    error_response = ValidationErrorResponse(
        code=HTTP_422_UNPROCESSABLE_CONTENT,
        description="Input validation error",
        source=f"ValidationError: {_get_exception_source()}",
        details=ValidationErrorDetails(
            errors=errors, method=req.method, url=str(req.url)
        ),
    )
    return JSONResponse(
        status_code=HTTP_422_UNPROCESSABLE_CONTENT,
        content=error_response.model_dump(by_alias=True),
    )


def value_error_exception_handler(req: Request, exc: ValueError):
    error_source = _get_exception_source()
    logger.error(f"ValueError: {exc} | URL: {req.url} | Source: {error_source}")
    logger.error(traceback.format_exc())
    error_response = ErrorResponse(
        code=HTTP_400_BAD_REQUEST,
        description=str(exc),
        source=error_source,
        details=ErrorResponseDetail(method=req.method, url=str(req.url)),
    )
    return JSONResponse(
        status_code=HTTP_400_BAD_REQUEST,
        content=error_response.model_dump(by_alias=True),
    )


def unhandled_exception_handler(req: Request, exc: Exception):
    error_source = _get_exception_source()
    logger.error(
        f"Unhandled Exception: {exc} | URL: {req.url} | Source: {error_source}"
    )
    logger.error(traceback.format_exc())

    error_response = ErrorResponse(
        code=HTTP_500_INTERNAL_SERVER_ERROR,
        description=str(exc),
        source=error_source,
        details=ErrorResponseDetail(method=req.method, url=str(req.url)),
    )
    return JSONResponse(
        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump(by_alias=True),
    )
