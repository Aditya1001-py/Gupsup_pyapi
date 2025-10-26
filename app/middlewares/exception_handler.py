from pydantic import ValidationError
from starlette.responses import Response
from fastapi import Request, HTTPException
from typing import Awaitable, Callable
from starlette.middleware.base import BaseHTTPMiddleware

from ..core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    value_error_exception_handler,
    unhandled_exception_handler,
)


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
