from fastapi import WebSocket
from punq import Container
from logging import getLogger
from starlette.types import ASGIApp, Receive, Scope, Send
from user_agents.parsers import UserAgent, parse as parse_user_agent

from ..schemas.enums import Platform
from ..schemas.context import RequestContext
from ..core.base import UniqueId
from ..core.utils import parse_enum
from ..core.config import AppConfig
from ..core.constants import (
    REQUEST_HEADER_APP_ID,
    REQUEST_HEADER_CLIENT_VERSION,
    REQUEST_HEADER_DEVICE_ID,
    REQUEST_HEADER_PLATFORM,
    REQUEST_HEADER_LANGUAGE_ID,
    REQUEST_STATE_CONTAINER,
)
from ..container import resolve

_LOGGER = getLogger(__name__)

class WebSocketContextMiddleware:
    """
    WebSocket middleware that initializes and attaches a per-connection dependency
    injection container enriched with contextual metadata such as client IP, device
    info, user-agent, platform type, and more.

    This mirrors the functionality of RequestContextMiddleware but for WebSocket
    connections, allowing downstream WebSocket handlers to access connection-specific
    metadata through DI.

    Attributes:
        app (ASGIApp): The ASGI application to wrap.
        _root_container (Container): The Punq DI container to derive per-connection containers from.
        _settings (AppConfig): Application configuration.
    """

    def __init__(self, app: ASGIApp, container: Container):
        self.app = app
        self.__root_container = container
        self.__settings = resolve(AppConfig, container)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """
        ASGI application entrypoint.

        If the connection type is 'websocket', enrich the scope with a per-connection
        container and request context. Otherwise, pass through to the next application.
        """
        
        if scope["type"] != "websocket":
            await self.app(scope, receive, send)
            return
        
        _LOGGER.debug("WebSocketContextMiddleware: New connection")
        websocket = WebSocket(scope, receive, send)
        context = self.__create_context(websocket)
        container = self.__root_container.child()
        container.register(RequestContext, instance=context)

        if "state" not in scope:
            scope["state"] = {}
        scope["state"][REQUEST_STATE_CONTAINER] = container
        await self.app(scope, receive, send)
        _LOGGER.debug("WebSocketContextMiddleware: Connection closed")

    def __create_context(self, websocket: WebSocket) -> RequestContext:
        """
        Create RequestContext from WebSocket connection information.

        Args:
            websocket: The WebSocket connection instance.

        Returns:
            RequestContext: Context object with connection metadata.
        """
        headers = dict(websocket.headers)
        user_agent_header_value = headers.get("user-agent", "")
        user_agent = parse_user_agent(user_agent_header_value)

        client_host = self.__get_client_ip(websocket)
        ip_address = headers.get("x-forwarded-for", client_host)
        if "," in ip_address:
            ip_address = ip_address.split(",")[0].strip()

        platform = parse_enum(
            enum_cls=Platform,
            val=headers.get(REQUEST_HEADER_PLATFORM.lower()),
            fallback=Platform.COMMON.value,
        )

        host_protocol = headers.get("x-forwarded-proto", "ws")
        host_address = headers.get("x-forwarded-host", client_host)
        device_id = headers.get(REQUEST_HEADER_DEVICE_ID.lower())
        language_id = headers.get(REQUEST_HEADER_LANGUAGE_ID.lower())
        package_name = headers.get(REQUEST_HEADER_APP_ID.lower())

        # Create and return context
        context = RequestContext(
            platform=platform,
            ip_address=ip_address,
            is_production=self.__settings.is_production,
            client_version=headers.get(REQUEST_HEADER_CLIENT_VERSION.lower(), "0.0.0"),
            user_agent=user_agent_header_value,
            device_id=(UniqueId(device_id) if device_id else None),
            package_name=(package_name.strip() if package_name else None),
            device_type=self.__get_device_type(user_agent),
            os_name=user_agent.os.family,
            os_version=user_agent.os.version_string,
            browser_name=user_agent.browser.family,
            browser_version=user_agent.browser.version_string,
            host_url=f"{host_protocol}://{host_address}",
            language_id=(UniqueId(language_id) if language_id else None),
        )

        return context

    def __get_client_ip(self, websocket: WebSocket) -> str:
        """
        Extract client IP address from WebSocket connection.

        Args:
            websocket: The WebSocket connection instance.

        Returns:
            str: Client IP address or "0.0.0.0" if not available.
        """
        if websocket.client and hasattr(websocket.client, "host"):
            return websocket.client.host
        return "0.0.0.0"

    def __get_device_type(self, user_agent: UserAgent) -> str:
        """
        Determine device type from user agent.

        Args:
            user_agent: Parsed user agent object.

        Returns:
            str: Device type (Mobile, Tablet, PC, Bot, or Unknown).
        """
        if user_agent.is_mobile:
            return "Mobile"
        elif user_agent.is_tablet:
            return "Tablet"
        elif user_agent.is_pc:
            return "PC"
        elif user_agent.is_bot:
            return "Bot"
        else:
            return "Unknown"
