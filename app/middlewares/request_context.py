from fastapi import Request
from punq import Container
from typing import Awaitable, Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from user_agents import parse as parse_user_agent

from ..schemas.enums import Platform
from ..schemas.context import RequestContext
from ..core.utils import parse_enum
from ..core.config import AppConfig
from ..core.constants import (
    REQUEST_HEADER_APP_ID,
    REQUEST_HEADER_CLIENT_VERSION,
    REQUEST_HEADER_DEVICE_ID,
    REQUEST_HEADER_PLATFORM,
    REQUEST_HEADER_LANGUAGE_ID,
    REQUEST_STATE_CONTAINER,
    SKIP_VERSION_CHECK_PATHS,
)
from ..container import resolve


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Middleware that initializes and attaches a per-request dependency injection
    container enriched with contextual metadata such as client IP, device info,
    user-agent, platform type, and more.

    This allows downstream services and handlers to access request-specific
    metadata through DI.

    Attributes:
      container (Container): The Punq DI container to derive per-request containers from.
    """

    def __init__(self, app, container: Container):
        super().__init__(app)
        self._root_container = container
        self._settings = resolve(AppConfig, container)

    def skip_version_check(self, req: Request) -> bool:
        return req.url.path in SKIP_VERSION_CHECK_PATHS

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Get user agent string from the headers and parse it
        user_agent_header_value = request.headers.get("User-Agent", "")
        user_agent = parse_user_agent(user_agent_header_value)

        # Get IP address, falling back to client host if no forwarded header is found
        client_host = getattr(request.client, "host", "0.0.0.0")
        ip_address = (
            request.headers.get("X-Forwarded-For", client_host).split(",")[0].strip()
        )

        # Parse platform from the headers with a fallback value
        platform = parse_enum(
            Platform,
            request.headers.get(REQUEST_HEADER_PLATFORM, Platform.COMMON.value),
        )

        host_protocol = request.headers.get("X-Forwarded-Proto", "http")
        host_address = request.headers.get("X-Forwarded-Host", client_host)

        # Extract device type based on user agent
        device_type = (
            "Mobile"
            if user_agent.is_mobile
            else (
                "Tablet"
                if user_agent.is_tablet
                else (
                    "PC"
                    if user_agent.is_pc
                    else "Bot" if user_agent.is_bot else "Unknown"
                )
            )
        )
        context = RequestContext(
            ip_address=ip_address,
            is_production=self._settings.is_production,
            platform=platform if platform else Platform.COMMON,
            client_version=request.headers.get(REQUEST_HEADER_CLIENT_VERSION, "0.0.0"),
            user_agent=user_agent_header_value,
            device_id=request.headers.get(REQUEST_HEADER_DEVICE_ID, None),
            package_name=request.headers.get(REQUEST_HEADER_APP_ID, None),
            device_type=device_type,
            os_name=user_agent.os.family,
            os_version=user_agent.os.version_string,
            browser_name=user_agent.browser.family,
            browser_version=user_agent.browser.version_string,
            host_url=f"{host_protocol}://{host_address}",
            language_id=request.headers.get(REQUEST_HEADER_LANGUAGE_ID),
        )

        if pkg_name := context.package_name:
            context.package_name = pkg_name.strip()

        # Create per-request child container and register RequestContext
        request_container = self._root_container.child()
        request_container.register(RequestContext, instance=context)

        setattr(request.state, REQUEST_STATE_CONTAINER, request_container)
        return await call_next(request)
