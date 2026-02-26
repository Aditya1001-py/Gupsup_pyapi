from fastapi import Request, HTTPException, WebSocket, WebSocketException
from punq import Container
from typing import Awaitable, Callable, List, Optional, cast
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from starlette.status import WS_1008_POLICY_VIOLATION
from packaging.version import Version
from logging import getLogger

from ..schemas.enums import Platform
from ..core.constants import (
    REQUEST_STATE_CONTAINER,
    SKIP_VERSION_CHECK_PATHS,
)
from ..core.exceptions import http_exception_handler
from ..schemas.context import RequestContext
from ..container import resolve

_LOGGER = getLogger(__name__)


class ValidateClientMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate incoming client requests based on platform type and minimum supported version.

    This middleware enforces that only requests from allowed platforms (e.g., Android, Web) and with
    versions greater than or equal to a specified minimum version are processed further. Requests from
    unsupported platforms or with outdated versions are rejected with an appropriate error message.

    Attributes:
      allowed_clients (List[Platform]): List of supported platform types allowed to access the API.
      restrict_message (Optional[str]): Custom message returned in the error response for invalid platforms or versions.

    Checks are skipped for paths defined in `SKIP_VERSION_CHECK_PATHS`.
    """

    def __init__(
        self,
        app,
        min_version: Optional[str] = None,
        allowed_clients: List[Platform] = [],
        restrict_message: Optional[str] = None,
    ):
        super().__init__(app)
        self.__min_version = min_version
        self.__allowed_clients = allowed_clients
        self.__restrict_message = restrict_message or (
            "आपका APP पुराना हो गया है। कृपया इसे अपडेट करें ताकि आप इसे इस्तेमाल कर सकें।"
        )

    def __skip_version_check(self, req: Request) -> bool:
        return req.url.path in SKIP_VERSION_CHECK_PATHS

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        container = cast(Container, getattr(request.state, REQUEST_STATE_CONTAINER))
        request_ctx = resolve(RequestContext, container)

        if (
            self.__allowed_clients
            and (request_ctx.platform not in self.__allowed_clients)
            and not self.__skip_version_check(request)
        ):
            return http_exception_handler(
                req=request,
                exc=HTTPException(status_code=426, detail=self.__restrict_message),
            )

        if (
            self.__min_version
            and Version(str(request_ctx.client_version)) < Version(self.__min_version)
            and not self.__skip_version_check(request)
        ):
            return http_exception_handler(
                req=request,
                exc=HTTPException(status_code=426, detail=self.__restrict_message),
            )

        return await call_next(request)


class WebSocketValidateClientMiddleware:
    """
    Middleware to validate incoming WebSocket client connections based on platform type and minimum supported version.

    This middleware enforces that only connections from allowed platforms (e.g., Android, Web) and with
    versions greater than or equal to a specified minimum version are accepted. Connections from
    unsupported platforms or with outdated versions are rejected with an appropriate error message.

    Attributes:
        allowed_clients (List[Platform]): List of supported platform types allowed to connect via WebSocket.
        restrict_message (Optional[str]): Custom message returned in the error response for invalid platforms or versions.

    Checks are skipped for paths defined in `SKIP_VERSION_CHECK_PATHS`.
    """

    def __init__(
        self,
        app,
        min_version: Optional[str] = None,
        allowed_clients: List[Platform] = [],
        restrict_message: Optional[str] = None,
    ) -> None:
        self.__app = app
        self.__min_version = min_version
        self.__allowed_clients = allowed_clients
        self.__restrict_message = restrict_message or (
            "आपका APP पुराना हो गया है। कृपया इसे अपडेट करें ताकि आप इसे इस्तेमाल कर सकें।"
        )

    def __skip_version_check(self, path: str) -> bool:
        """Check if the WebSocket path should skip version validation."""
        return path in SKIP_VERSION_CHECK_PATHS

    def __get_websocket_path(self, websocket: WebSocket) -> str:
        """Extract the path from WebSocket scope."""
        return websocket.scope.get("path", "unknown")

    async def __call__(self, scope, receive, send):

        if scope["type"] != "websocket":
            await self.__app(scope, receive, send)
            return

        _LOGGER.info("========== VALIDATE WEBSOCKET CLIENT MIDDLEWARE ==========")
        _LOGGER.debug("ValidateWebSocketClientMiddleware: New connection")
        websocket = WebSocket(scope, receive=receive, send=send)
        path = self.__get_websocket_path(websocket)

        # Skip validation for specific paths
        if self.__skip_version_check(path):
            await self.__app(scope, receive, send)
            _LOGGER.debug(
                "Skipped validation for path: %s",
                path,
            )
            return

        try:

            container = scope.get("state", {}).get(REQUEST_STATE_CONTAINER, None)
            if not container:
                _LOGGER.error("Container not found in scope state for WebSocket validation")
                await self.__app(scope, receive, send)
                return
                
            request_ctx = resolve(RequestContext, container)

            if self.__allowed_clients and (
                request_ctx.platform not in self.__allowed_clients
            ):
                _LOGGER.debug(
                    "Connection rejected - Unsupported platform: %s",
                    str(request_ctx.platform),
                )
                raise WebSocketException(
                    code=WS_1008_POLICY_VIOLATION,
                    reason=self.__restrict_message,
                )

            if self.__min_version and Version(
                str(request_ctx.client_version)
            ) < Version(self.__min_version):
                _LOGGER.debug(
                    "Connection rejected - Outdated version: %s",
                    str(request_ctx.client_version),
                )
                raise WebSocketException(
                    code=WS_1008_POLICY_VIOLATION,
                    reason=self.__restrict_message,
                )

            await self.__app(scope, receive, send)
            _LOGGER.debug(
                "Connection accepted - Platform: %s, Version: %s",
                str(request_ctx.platform),
                str(request_ctx.client_version),
            )

        except WebSocketException:
            raise

        except Exception as exc:
            _LOGGER.exception(
                "Error during validation for path %s: %s",
                str(exc),
                path,
            )
            raise WebSocketException(
                code=WS_1008_POLICY_VIOLATION,
                reason=str(exc),
            )
