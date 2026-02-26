from pydantic import ValidationError
from starlette.responses import Response
from fastapi import Request, HTTPException, WebSocket, WebSocketDisconnect
from typing import Awaitable, Callable
from logging import getLogger
from starlette.middleware.base import BaseHTTPMiddleware

from ..core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    value_error_exception_handler,
    unhandled_exception_handler,
    websocket_disconnect_handler,
    websocket_validation_exception_handler,
    websocket_value_error_exception_handler,
    websocket_unhandled_exception_handler,
)

_LOGGER = getLogger(__name__)


class ExceptionHandlerMiddleware(BaseHTTPMiddleware):
    """
    Middleware to catch and handle exceptions raised during request processing.

    This middleware intercepts any unhandled exceptions thrown during the
    request lifecycle and maps them to appropriate exception handlers based on
    exception type. It ensures consistent response formatting and avoids
    exposing stack traces or unstructured errors to the client.

    Supported exception types:
      - HTTPException: handled by `http_exception_handler`
      - ValidationError: handled by `validation_exception_handler`
      - ValueError: handled by `value_error_exception_handler`
      - Any other Exception: handled by `unhandled_exception_handler`
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        try:
            response = await call_next(request)
            return response

        except HTTPException as http_exc:
            return http_exception_handler(req=request, exc=http_exc)

        except ValidationError as val_exc:
            return validation_exception_handler(req=request, exc=val_exc)

        except ValueError as val_exc:
            return value_error_exception_handler(req=request, exc=val_exc)

        except Exception as exc:
            return unhandled_exception_handler(req=request, exc=exc)


class WebSocketExceptionMiddleware:
    """
    ASGI Middleware for handling WebSocket exceptions.

    Catches all exceptions in WebSocket connections and routes them
    to appropriate handlers, maintaining the same error structure as HTTP.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
       
        if scope["type"] != "websocket":
            await self.app(scope, receive, send)
            return

        _LOGGER.debug("WebSocketExceptionMiddleware: New connection")
        websocket = WebSocket(scope, receive=receive, send=send)

        try:
            await self.app(scope, receive, send)
            _LOGGER.debug("WebSocketExceptionMiddleware: Connection closed normally")
        except WebSocketDisconnect as exc:
            await websocket_disconnect_handler(websocket, exc)
        except ValidationError as exc:
            await websocket_validation_exception_handler(socket=websocket, exception=exc)
        except ValueError as exc:
            await websocket_value_error_exception_handler(websocket=websocket, exception=exc)
        except Exception as exc:
            await websocket_unhandled_exception_handler(websocket=websocket, exception=exc)
