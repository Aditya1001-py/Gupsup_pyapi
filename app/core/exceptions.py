from sys import exc_info
from typing import Optional
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from traceback import extract_tb, format_exc
from pydantic import ValidationError
from logging import getLogger
from starlette.status import (
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_400_BAD_REQUEST,
    WS_1011_INTERNAL_ERROR,
    WS_1008_POLICY_VIOLATION,
)
from starlette.websockets import WebSocketState
from ..schemas.responses import (
    ErrorResponse,
    ErrorResponseDetail,
    ValidationErrorDetails,
    ValidationErrorItem,
    ValidationErrorResponse,
)
from ..schemas.websockets import WebSocketErrorEvent, WebSocketIncomingEvent


_LOGGER = getLogger(__name__)


def _get_exception_source() -> str:
    """Extracts the source of the last error from the traceback."""
    try:
        _, _, tb = exc_info()
        if tb is None:
            return "No traceback available"

        # Extract frames from the traceback
        frames = extract_tb(tb)
        if not frames:
            return "No frames in traceback"

        # Filter out external library frames (site-packages, venv, etc.)
        app_frames = []
        for frame in frames:
            filename = frame.filename.lower()
            if (
                "site-packages" not in filename
                and "venv" not in filename
                and "lib" not in filename
                and "app" in filename
            ):
                app_frames.append(frame)

        # Use app frames if available, otherwise use the last frame
        target_frame = app_frames[-1] if app_frames else frames[-1]

        # Get just the filename without full path for cleaner output
        filename = target_frame.filename.split("\\")[-1].split("/")[-1]
        return f"{filename}:{target_frame.lineno} in {target_frame.name}()"

    except Exception as e:
        return f"Source extraction failed: {str(e)}"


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
    _LOGGER.error(
        f"ValueError: {exc} | URL: {req.url} | Source: {error_source}\nTraceback:\n{format_exc()}"
    )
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
    _LOGGER.error(
        f"Unhandled Exception: {exc} | URL: {req.url} | Source: {error_source}\nTraceback:\n{format_exc()}"
    )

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


def _get_websocket_path(websocket: WebSocket) -> str:
    """Extract the path from WebSocket scope."""
    return websocket.scope.get("path", "unknown")


async def _send_error_and_close(
    socket: WebSocket, payload: WebSocketErrorEvent, close: bool = False
) -> None:
    """
    Send error message through WebSocket with optional connection closure.

    Args:
        socket: The WebSocket connection
        payload: WebSocketErrorEvent instance with error details
        close: Whether to close the connection after sending error (default: False)
    """
    try:
        if socket.client_state == WebSocketState.CONNECTED:
            await socket.send_json(payload.model_dump(by_alias=True, mode='json'))
            if close:
                await socket.close(code=payload.error.code)
                _LOGGER.debug(f"WebSocket closed with code {payload.error.code}")
            else:
                _LOGGER.debug("Error sent, connection kept alive")
    except Exception:
        _LOGGER.exception("Failed to send error through WebSocket.")


async def websocket_disconnect_handler(
    websocket: WebSocket, exception: WebSocketDisconnect
) -> None:
    """
    Handle WebSocket disconnection (normal closure).

    Args:
        websocket: The WebSocket connection
        exception: WebSocketDisconnect exception
    """
    path = _get_websocket_path(websocket)
    _LOGGER.debug(
        "WebSocket disconnected from %s with [Code:%d], Reson:%s",
        path,
        exception.code,
        exception.reason,
    )


async def websocket_validation_exception_handler(
    socket: WebSocket,
    exception: ValidationError,
    event: Optional[WebSocketIncomingEvent] = None,
) -> None:
    """
    Handle Pydantic validation errors in WebSocket messages.

    Args:
        websocket: The WebSocket connection
        exception: ValidationError exception
    """
    errors = []
    for error in exception.errors():
        field = error["loc"][-1]
        field_str = str(field) if isinstance(field, (str, int, float)) else "unknown"

        validation_error = ValidationErrorItem(
            field=field_str,
            location=list(map(str, error["loc"])),
            message=error["msg"],
        )
        errors.append(validation_error)

    path = _get_websocket_path(socket)
    error_source = _get_exception_source()
    error_payload = WebSocketErrorEvent(
        id=event.id if event else None,
        incoming_event=event.event if event else None,
        error=ErrorResponse(
            code=WS_1008_POLICY_VIOLATION,
            description="Input validation error",
            source=f"ValidationError: {error_source}",
            details=ValidationErrorDetails(errors=errors, method="WEBSOCKET", url=path),
        ),
    )
    await _send_error_and_close(socket, error_payload, close=False)


async def websocket_value_error_exception_handler(
    websocket: WebSocket,
    exception: ValueError,
    event: Optional[WebSocketIncomingEvent] = None,
) -> None:
    """
    Handle ValueError exceptions in WebSocket connections.

    Args:
        websocket: The WebSocket connection
        exception: ValueError exception
        event: Optional incoming event that caused the error
    """
    path = _get_websocket_path(websocket)
    error_source = _get_exception_source()
    _LOGGER.error(
        "ValueError in WebSocket: %s | Source: %s\nTraceback:\n%s",
        exception,
        error_source,
        format_exc(),
    )

    error_payload = WebSocketErrorEvent(
        id=event.id if event else None,
        incoming_event=event.event if event else None,
        error=ErrorResponse(
            code=WS_1008_POLICY_VIOLATION,
            description=str(exception),
            source=error_source,
            details=ErrorResponseDetail(method="WEBSOCKET", url=path),
        ),
    )
    await _send_error_and_close(websocket, error_payload, close=False)


async def websocket_unhandled_exception_handler(
    websocket: WebSocket,
    exception: Exception,
    event: Optional[WebSocketIncomingEvent] = None,
) -> None:
    """
    Handle unhandled exceptions in WebSocket connections.

    Args:
        websocket: The WebSocket connection
        exception: Exception
        event: Optional incoming event that caused the error
    """
    path = _get_websocket_path(websocket)
    error_source = _get_exception_source()
    _LOGGER.error(
        "Unhandled Exception in WebSocket: %s Source: %s\nTraceback:\n%s",
        exception,
        error_source,
        format_exc(),
    )

    error_payload = WebSocketErrorEvent(
        id=event.id if event else None,
        incoming_event=event.event if event else None,
        error=ErrorResponse(
            code=WS_1011_INTERNAL_ERROR,
            description=str(exception),
            source=error_source,
            details=ErrorResponseDetail(method="WEBSOCKET", url=path),
        ),
    )
    await _send_error_and_close(websocket, error_payload, close=False)
