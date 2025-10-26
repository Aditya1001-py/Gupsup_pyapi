from fastapi import Request, HTTPException
from punq import Container
from typing import Awaitable, Callable, List, Optional, cast
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from packaging.version import Version

from ..enums.common import ApiClient
from ..core.constants import (
    REQUEST_STATE_CONTAINER,
    SKIP_VERSION_CHECK_PATHS,
)
from ..core.exceptions import http_exception_handler
from ..dtos.contexts import RequestContext
from ..dependencies.container import resolve, Container


class ValidateClientMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate incoming client requests based on API client type and minimum supported version.

    This middleware enforces that only requests from allowed API clients (e.g., Android, Web) and with
    versions greater than or equal to a specified minimum version are processed further. Requests from
    unsupported clients or with outdated versions are rejected with an appropriate error message.

    Attributes:
      allowed_clients (List[ApiClient]): List of supported client types allowed to access the API.
      restrict_message (Optional[str]): Custom message returned in the error response for invalid clients or versions.

    Checks are skipped for paths defined in `SKIP_VERSION_CHECK_PATHS`.
    """

    def __init__(
        self,
        app,
        min_version: Optional[str] = None,
        allowed_clients: List[ApiClient] = [],
        restrict_message: Optional[str] = None,
    ):
        super().__init__(app)
        self._min_version = min_version
        self._allowed_clients = allowed_clients
        self._restrict_message = restrict_message or (
            "आपका APP पुराना हो गया है। कृपया इसे अपडेट करें ताकि आप इसे इस्तेमाल कर सकें।"
        )

    def _skip_version_check(self, req: Request) -> bool:
        return req.url.path in SKIP_VERSION_CHECK_PATHS

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        container = cast(Container, getattr(request.state, REQUEST_STATE_CONTAINER))
        request_ctx = resolve(RequestContext, container)

        if (
            self._allowed_clients
            and (request_ctx.api_client not in self._allowed_clients)
            and not self._skip_version_check(request)
        ):
            return http_exception_handler(
                req=request,
                exc=HTTPException(status_code=426, detail=self._restrict_message),
            )

        if (
            self._min_version
            and Version(str(request_ctx.client_version)) < Version(self._min_version)
            and not self._skip_version_check(request)
        ):
            return http_exception_handler(
                req=request,
                exc=HTTPException(status_code=426, detail=self._restrict_message),
            )

        return await call_next(request)
