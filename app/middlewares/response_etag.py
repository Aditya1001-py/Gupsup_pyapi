from fastapi import Request
from hashlib import sha256
from typing import Awaitable, Callable
from fastapi.concurrency import iterate_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from ..core.utils import parse_bool
from ..core.constants import REQUEST_STATE_SKIP_ETAG
from ..core.logging import get_logger


_LOGGER = get_logger(__name__)
TEXT_CONTENT_TYPES = ("application/json", "text/html", "application/xml", "text/plain")


class ResponseETagMiddleware(BaseHTTPMiddleware):
    """Middleware that adds ETag headers to GET responses for cache validation.

    This middleware:
    - Applies only to successful (200 OK) GET requests.
    - Skips ETag generation if `request.state.skip_etag` is set to True.
    - Skips ETag if the query parameter `bypassCache=true` is present.
    - Supports `If-None-Match` header for conditional GETs and returns 304 if matched.
    - Only processes text-based content types (JSON, HTML, XML, plain text).

    ETag is generated using SHA256 hash of the response body.
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        bypass_cache = parse_bool(request.query_params.get("bypassCache", "false"))
        if request.method != "GET" or bypass_cache:
            return await call_next(request)

        response = await call_next(request)
        content_type = response.headers.get("content-type", "").lower()

        if (
            response.status_code == 200
            and "content-length" in response.headers
            and any(content_type.startswith(t) for t in TEXT_CONTENT_TYPES)
            and not getattr(request.state, REQUEST_STATE_SKIP_ETAG, False)
        ):
            try:
                res_body = [section async for section in response.body_iterator]  # type: ignore
                response.body_iterator = iterate_in_threadpool(iter(res_body))  # type: ignore
                etag = sha256(b"".join(res_body)).hexdigest()

                response.headers["ETag"] = etag

                if_match = request.headers.get("If-None-Match")
                if if_match and if_match.strip() == etag:
                    return Response(status_code=304)

            except Exception as e:
                _LOGGER.exception(
                    "Failed to implement ETAG",
                    extra={"method": request.method, "url": request.url},
                )

        return response
