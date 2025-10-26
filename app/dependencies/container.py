from typing import Type, TypeVar, cast
from punq import Container, Scope
from httpx import Client, AsyncClient
from ..db.session import AppDb
from ..db.repository import Repository
from ..core.config import (
    Settings,
    DatabaseSettings,
    LogSettings,
    JWTSettings,
    CelerySettings,
    BunnySettings,
    CacheSettings,
    SmsSettings,
    get_cache_settings,
)
from ..core.base import HandlerMeta
from ..core.cache import (
    ICacheStore,
    ICacheKeyService,
    CacheKeyService,
    RedisCacheStore,
    DiskCacheStore,
)
from ..models.base import REGISTERED_ENTITIES
from ..services.oauth import IOAuthService, OAuthService
from ..services.locker import ILockerService, LockerService
from ..services.devices import IDeviceService, DeviceService
from ..services.parties import IPartyService, PartyService
from ..services.products import IProductService, ProductService
from ..services.language import ILanguageService, LanguageService
from ..helpers.bunny import IBunnyStorage, BunnyStorage
from ..helpers.razorpay import IRazorpay, Razorpay
from ..helpers.mixpanel import IMixpanelClient, MixpanelClient
from ..helpers.messaging import IMessagingClient, MessagingClient
from ..dtos.contexts import UserContext, RequestContext
from ..enums.common import AuthProvider

T = TypeVar("T")


def initialize_container(is_tasks: bool = False) -> Container:
    """Initialize DI container"""
    container = Container()

    # Config
    container.register(Settings, instance=Settings(), scope=Scope.singleton)
    container.register(LogSettings, instance=LogSettings(), scope=Scope.singleton)
    container.register(JWTSettings, instance=JWTSettings(), scope=Scope.singleton)
    container.register(BunnySettings, instance=BunnySettings(), scope=Scope.singleton)
    container.register(
        DatabaseSettings, instance=DatabaseSettings(), scope=Scope.singleton
    )
    container.register(CelerySettings, instance=CelerySettings(), scope=Scope.singleton)  # type: ignore
    container.register(SmsSettings, instance=SmsSettings(), scope=Scope.singleton)

    cache_settings = get_cache_settings()
    container.register(CacheSettings, instance=cache_settings, scope=Scope.singleton)

    # Resources & Contexts
    container.register(Client, instance=Client(), scope=Scope.singleton)
    container.register(AsyncClient, instance=AsyncClient(), scope=Scope.singleton)
    container.register(AppDb, factory=AppDb, scope=Scope.singleton)

    container.register(ICacheKeyService, CacheKeyService, scope=Scope.singleton)
    container.register(ICacheStore, DiskCacheStore, scope=Scope.singleton)
    if cache_settings.redis_enabled:
        container.register(ICacheStore, RedisCacheStore, scope=Scope.singleton)

    user_context = (
        UserContext(
            id="6828642e5ac6ef83cc6d8036",
            login_id="6828657af874cdd6cfedd7bd",
            username="backgroundtask",
            first_name="Background",
            last_name="Task",
            email_id="backgroundtask@drawfix.in",
            provider=AuthProvider.DEFAULT,
            provider_key="backgroundtask@drawfix.in",
        )
        if is_tasks
        else UserContext()
    )
    container.register(UserContext, instance=user_context)
    container.register(RequestContext, instance=RequestContext(ip_address="0.0.0.0"))

    # Register Repository[Entity] for all entity classes found.
    for entity_cls in REGISTERED_ENTITIES:
        container.register(
            Repository[entity_cls],
            factory=lambda entity_cls=entity_cls: Repository(
                entity_type=entity_cls, db=cast(AppDb, container.resolve(AppDb))
            ),
            scope=Scope.singleton,
        )

    # Services
    container.register(ILockerService, LockerService)
    container.register(IDeviceService, DeviceService)
    container.register(IPartyService, PartyService)
    container.register(IProductService, ProductService)
    container.register(IOAuthService, OAuthService)
    container.register(ILanguageService, LanguageService)

    # Helpers
    container.register(IRazorpay, Razorpay)
    container.register(IBunnyStorage, BunnyStorage, scope=Scope.singleton)
    container.register(IMixpanelClient, MixpanelClient, scope=Scope.singleton)
    container.register(IMessagingClient, MessagingClient, scope=Scope.singleton)

    # CQRS Handlers
    for handler in HandlerMeta.registered_handlers:
        container.register(handler)

    return container


def resolve(typ: Type[T], container: Container) -> T:
    return cast(T, container.resolve(typ))
