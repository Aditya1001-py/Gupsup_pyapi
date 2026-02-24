from logging import getLogger
from typing import Type, cast, Optional, Union, List, Callable, Dict

from bson import ObjectId
from fastapi import Path, Request, Header, HTTPException, WebSocket, WebSocketException
from httpx import Client, AsyncClient
from punq import Container, Scope
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    WS_1000_NORMAL_CLOSURE,
)

from .core.base import HandlerMeta, UniqueId
from .core.cache import (
    ICacheStore,
    ICacheKeyService,
    CacheKeyService,
    RedisCacheStore,
    DiskCacheStore,
)
from .core.config import (
    AppConfig,
    DatabaseConfig,
    LogConfig,
    JWTConfig,
    CeleryConfig,
    BunnyConfig,
    CacheConfig,
    SmsConfig,
    get_app_config,
    get_log_config,
    get_celery_config,
    get_cache_config, Settings,
)
from .core.constants import (
    LOCALHOST_IPS,
    REQUEST_STATE_CONTAINER,
    REQUEST_STATE_SKIP_ETAG,
    REQUEST_HEADER_PLATFORM,
    REQUEST_HEADER_CLIENT_VERSION,
    REQUEST_HEADER_LANGUAGE_ID,
)
from .core.utils import T
from .data.models.base import REGISTERED_ENTITIES
from .data.repository import Repository
from .data.session import MongoDb
# from .core.pubsub import IPubSub, RedisPubSub, LocalPubSub
from .helpers.bunny import IBunnyStorage, BunnyStorage
from .helpers.messaging import IMessagingClient, MessagingClient
from .helpers.razorpay import IRazorpay, Razorpay
# from .helpers.zegocloud import ZegoCloud, IZegoCloud
# from .helpers.firebase import Firebase, IFirebase
from .services.devices import IDeviceService, DeviceService
from .services.locker import ILockerService, LockerService
from .services.oauth import IOAuthService, OAuthService
from .services.products import IProductService, ProductService
from .services.ratings import IRatingService, RatingService

#from .services.presence import IPresenceService, PresenceService
#from .services.wallet import IWalletService, WalletService
#from .services.chatmessages import IChatMessageService, ChatMessageService
#from .services.conversations import IConversationService, ConversationService
#from .services.calllogs import ICallLogService, CallLogService


_LOGGER = getLogger(__name__)


def initialize_container(is_tasks: bool = False) -> Container:
    """Initialize DI container"""
    container = Container()

    # Config - Use factory functions where available, direct instantiation otherwise
    container.register(AppConfig, instance=get_app_config(), scope=Scope.singleton)
    container.register(LogConfig, instance=get_log_config(), scope=Scope.singleton)
    container.register(JWTConfig, instance=JWTConfig(), scope=Scope.singleton)
    container.register(BunnyConfig, instance=BunnyConfig(), scope=Scope.singleton)
    container.register(DatabaseConfig, instance=DatabaseConfig(), scope=Scope.singleton)
    container.register(
        CeleryConfig, instance=get_celery_config(), scope=Scope.singleton
    )
    container.register(SmsConfig, instance=SmsConfig(), scope=Scope.singleton)
    container.register(Settings, instance=Settings(), scope=Scope.singleton)

    cache_config = get_cache_config()
    container.register(CacheConfig, instance=cache_config, scope=Scope.singleton)

    # Resources & Contexts
    container.register(Client, instance=Client(), scope=Scope.singleton)
    container.register(AsyncClient, instance=AsyncClient(), scope=Scope.singleton)
    container.register(MongoDb, factory=MongoDb, scope=Scope.singleton)

    container.register(ICacheKeyService, CacheKeyService, scope=Scope.singleton)
    container.register(ICacheStore, DiskCacheStore, scope=Scope.singleton)
    if cache_config.redis_enabled:
        container.register(ICacheStore, RedisCacheStore, scope=Scope.singleton)


    # Register Repository[Entity] for all entity classes found.
    for entity_cls in REGISTERED_ENTITIES:
        container.register(
            Repository[entity_cls],
            factory=lambda entity_cls=entity_cls: Repository(
                entity_type=entity_cls, db=cast(MongoDb, container.resolve(MongoDb))
            ),
            scope=Scope.singleton,
        )

    # Services
    container.register(IDeviceService, DeviceService)
    container.register(ILockerService, LockerService)
    container.register(IOAuthService, OAuthService)
    container.register(IProductService, ProductService)
    container.register(IRatingService, RatingService)
    #container.register(IPresenceService, PresenceService)
    #container.register(IWalletService, WalletService)
    #container.register(IConversationService, ConversationService)
    #container.register(IChatMessageService, ChatMessageService)
    #container.register(ICallLogService, CallLogService)

    # Helpers
    container.register(IBunnyStorage, BunnyStorage)
    container.register(IMessagingClient, MessagingClient)
    container.register(IRazorpay, Razorpay)

    # CQRS Handlers
    for handler in HandlerMeta.registered_handlers:
        container.register(handler)

    return container


def resolve(typ: Type[T], container: Container) -> T:
    return cast(T, container.resolve(typ))


def allow_localhost_only(request: Request) -> None:
    """Dependency that restricts access to routes only for requests from localhost."""
    xff = request.headers.get("X-Forwarded-For")
    client_ip = (
        xff.split(",")[0].strip()
        if xff
        else request.client.host if request.client else "::1"
    )
    if client_ip in LOCALHOST_IPS:
        return

    raise HTTPException(
        status_code=HTTP_403_FORBIDDEN,
        detail="You do not have the necessary permissions to access this resource.",
    )


def authorize(permissions: Optional[Union[List[str], str]] = None, require_all: bool = False
) -> Callable:
    """
    HTTP-specific dependency function to enforce authorization based on required permissions.

    This function is specifically designed for HTTP endpoints.

    Args:
        permissions (Optional[Union[List[str], str]]): Required permission(s). Can be a string or list of strings.
        require_all (bool):
            - True: all permissions must be present.
            - False (default): at least one permission must be present.

    Raises:
        HTTPException: 401 if not authenticated, 403 if lacking permissions.

    Returns:
        Callable: A FastAPI dependency callable to be used with Depends in HTTP endpoints.
    """

    async def dependency(request: Request) -> None:
        _LOGGER.debug("Authorizing HTTP request...")

        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            _LOGGER.warning("HTTP authorization failed: User not authenticated")
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Unauthorized access. Please provide valid credentials.",
            )

        if not permissions:
            return

        scopes = get_permissions(request)
        check = all if require_all else any
        perms = [permissions] if isinstance(permissions, str) else permissions
        if not check(p in scopes for p in perms):
            _LOGGER.warning(
                f"HTTP authorization failed: User lacks permissions {perms}"
            )
            raise HTTPException(
                status_code=HTTP_403_FORBIDDEN,
                detail="You do not have the necessary permissions to access this resource.",
            )

    return dependency


def authorize_websocket(
    permissions: Optional[Union[List[str], str]] = None, require_all: bool = False
) -> Callable:
    """
    WebSocket-specific dependency function to enforce authorization based on required permissions.

    This function is specifically designed for WebSocket endpoints and should be used instead of
    authorize() for WebSocket connections to avoid Union type resolution issues in FastAPI.

    Args:
        permissions (Optional[Union[List[str], str]]): Required permission(s). Can be a string or list of strings.
        require_all (bool):
            - True: all permissions must be present.
            - False (default): at least one permission must be present.

    Raises:
        WebSocketException: Closes connection with code 1000 if authentication or permission check fails.

    Returns:
        Callable: A FastAPI dependency callable to be used with Depends in WebSocket endpoints.
    """

    _LOGGER.debug("Creating WebSocket authorization dependency...")

    async def dependency(socket: WebSocket) -> None:

        _LOGGER.debug("Authorizing WebSocket connection...")

        if not (user := getattr(socket, "user", None)):
            _LOGGER.warning("WebSocket authorization failed: User not authenticated")
            raise WebSocketException(
                code=WS_1000_NORMAL_CLOSURE,
                reason="Unauthorized access. Please provide valid credentials.",
            )

        if not getattr(user, "is_authenticated", False):
            _LOGGER.warning("WebSocket authorization failed: User not authenticated")
            raise WebSocketException(
                code=WS_1000_NORMAL_CLOSURE,
                reason="Unauthorized access. Please provide valid credentials.",
            )

        if not permissions:
            _LOGGER.info("No permissions required, authorized")
            return

        scopes = get_permissions(socket)
        check = all if require_all else any
        perms = [permissions] if isinstance(permissions, str) else permissions

        if not check(p in scopes for p in perms):
            _LOGGER.warning(
                f"WebSocket authorization failed: User lacks permissions {perms}"
            )
            raise WebSocketException(
                code=WS_1000_NORMAL_CLOSURE,
                reason="You do not have the necessary permissions to access this resource.",
            )

        _LOGGER.info("WebSocket authorized successfully")

    return dependency


def skip_etag(request: Request) -> None:
    """
    Marks the current request to skip ETag validation.

    This is typically used for routes where caching should be bypassed,
    such as dynamic or real-time responses.
    """
    setattr(request.state, REQUEST_STATE_SKIP_ETAG, True)


def get_default_headers(
    api_client: str = Header(None, alias=REQUEST_HEADER_PLATFORM),
    client_version: str = Header(None, alias=REQUEST_HEADER_CLIENT_VERSION),
    language_id: str = Header(None, alias=REQUEST_HEADER_LANGUAGE_ID),
) -> Dict[str, Optional[str]]:
    """
    Extracts default headers commonly used for client metadata.

    Args:
      api_client (str): The API client type (e.g., web, mobile).
      client_version (str): The version of the client app.

    Returns:
      Dict[str, Optional[str]]: Dictionary containing client metadata headers.
    """

    return {
        REQUEST_HEADER_PLATFORM: api_client,
        REQUEST_HEADER_CLIENT_VERSION: client_version,
        REQUEST_HEADER_LANGUAGE_ID: language_id,
    }


def get_container(request: Request) -> Container:
    """
    Retrieves the dependency injection container from the request or WebSocket state.

    Supports both HTTP requests and WebSocket connections, extracting the
    per-connection container from the appropriate state location.

    Args:
      request (Union[Request, WebSocket]): The current FastAPI request or WebSocket object.

    Returns:
      Container: The DI container instance for the current request/connection.

    Raises:
      RuntimeError: If the DI container is not found in the request/WebSocket state.
        This typically indicates that 'InjectContainerMiddleware' (for HTTP) or
        'WebSocketContextMiddleware' (for WebSocket) was not applied.
    """
    container = getattr(request.state, REQUEST_STATE_CONTAINER, None)
    if container is None:
        raise RuntimeError(
            "Dependency injection container not found in request.state. "
            "Make sure 'InjectContainerMiddleware' is added before accessing this dependency."
        )

    return container


def get_websocket_container(socket: WebSocket) -> Container:
    """
    Retrieves the dependency injection container from WebSocket state.

    This function is specifically designed for WebSocket endpoints and should be used instead of
    get_container() for WebSocket connections to avoid Union type resolution issues in FastAPI.

    Args:
      socket (WebSocket): The current FastAPI WebSocket object.

    Returns:
      Container: The DI container instance for the current WebSocket connection.

    Raises:
      RuntimeError: If the DI container is not found in socket.state.
        This typically indicates that WebSocket middleware was not applied properly.
    """

    container = getattr(socket.state, REQUEST_STATE_CONTAINER, None)
    if container is None:
        raise WebSocketException(
            "Dependency injection container not found in WebSocket state. "
            "Make sure WebSocket middleware is properly configured."
        )

    return container


def get_language_id(
    language_id: str = Header(..., alias=REQUEST_HEADER_LANGUAGE_ID)
) -> str:
    """
    FastAPI dependency that validates the presence and format of the 'X-Language-Id' header.

    Args:
      language_id (str): The value of the X-Language-Id header (automatically injected by FastAPI).

    Returns:
      str: The validated 24-character language ID.

    Raises:
      HTTPException:
        - If the header is missing.
        - If the value is not a valid 24-character ID (e.g., MongoDB ObjectId format).
    """
    if len(language_id) != 24:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid '{REQUEST_HEADER_LANGUAGE_ID}': "
                f"Expected a 24-character ID (e.g., MongoDB ObjectId), got {len(language_id)} characters."
            ),
        )

    return language_id


def get_permissions(request):
    """
    Extracts a list of permission scopes from the authenticated request.

    Args:
      request (Request): The incoming FastAPI request object.

    Returns:
      List[str]: A list of permission scopes if available, otherwise an empty list.
    """
    scopes = getattr(request.auth, "scopes", None)
    if isinstance(scopes, list):
        return scopes

    return []


def validate_object_id(
    description: UniqueId = "Unique identifier for the resource.",
    error_message: str = "Invalid or malformed ID in path parameter.",
):
    """Factory that returns a path validator for MongoDB ObjectId with dynamic description and error message."""

    async def _validator(id: UniqueId = Path(..., description=description)) -> UniqueId:
        if not ObjectId.is_valid(id):
            raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=error_message)
        return id

    return _validator
