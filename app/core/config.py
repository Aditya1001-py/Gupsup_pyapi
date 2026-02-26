from os import getenv
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from functools import lru_cache
from pydantic import AnyUrl, Field, BaseModel
from typing import List, Optional, Union
from pydantic_settings import BaseSettings, SettingsConfigDict

env = getenv("ENV", "local")
if env == "local":
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    print(f"Loading environment variables from: {env_path}")
    load_dotenv(dotenv_path=env_path, override=True)


class _BunnyStorageConfig(BaseModel):
    name: str = Field(..., description="The storage zone name in Bunny.net")
    password: str = Field(
        ..., description="The storage zone password for Bunny.net access"
    )
    endpoint: str = Field(
        "storage.bunnycdn.com", description="The Bunny.net storage API endpoint URL"
    )
    path: Optional[str] = Field(
        default=None,
        description="Prefix path within the storage zone for organizing files",
    )


class _BunnyCDNConfig(BaseModel):
    authkey: Optional[str] = Field(
        default=None, description="The authentication key for accessing Bunny.net CDN"
    )
    endpoint: str = Field(
        ..., description="The CDN endpoint base URL for serving content"
    )
    enabled_signed_url: bool = Field(
        default=False,
        description="Enable signed URLs for secure and time-limited CDN access",
    )


class BunnyConfig(BaseSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__", env_prefix="BUNNY_")

    pvt_storage: _BunnyStorageConfig = Field(
        default_factory=_BunnyStorageConfig,
        description="Private storage configuration for internal use",
    )
    pvt_cdn: _BunnyCDNConfig = Field(
        default_factory=_BunnyCDNConfig,
        description="Private CDN configuration for internal secure delivery",
    )
    storage: _BunnyStorageConfig = Field(
        default_factory=_BunnyStorageConfig,
        description="Public storage configuration for general use",
    )
    cdn: _BunnyCDNConfig = Field(
        default_factory=_BunnyCDNConfig,
        description="Public CDN configuration for general content delivery",
    )


class JWTConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JWT_")

    algorithm: str = Field(
        default="HS256",
        description="Algorithm used to sign the JWT tokens (e.g., HS256, RS256)",
    )
    secret: str = Field(
        default="68ef94d39c810aba137c9b07",
        description="Secret key used to sign JWT tokens",
    )
    expire_days: int = Field(
        default=1, description="Number of days before the access JWT token expires"
    )
    expire_minutes: Optional[int] = Field(
        default=None,
        description="Number of minutes before the access JWT token expires",
    )
    refresh_expire_days: int = Field(
        default=30, description="Number of days before the refresh JWT token expires"
    )
    refresh_expire_minutes: Optional[int] = Field(
        default=None,
        description="Number of minutes before the refresh JWT token expires",
    )

    @property
    def token_expiry(self) -> timedelta:
        if self.expire_minutes:
            return timedelta(minutes=self.expire_minutes)
        return timedelta(days=self.expire_days)

    @property
    def refresh_token_expiry(self) -> timedelta:
        if self.refresh_expire_minutes:
            return timedelta(minutes=self.refresh_expire_minutes)
        return timedelta(days=self.refresh_expire_days)


class _MongoConfig(BaseModel):
    """Configuration for MongoDB connection."""

    url: AnyUrl = Field(
        ...,
        description="MongoDB connection URI. ",
    )
    db: str = Field(
        ...,
        description="Name of the MongoDB database to connect to. ",
    )

    @property
    def connection_string(self) -> str:
        """Return the full MongoDB connection URI including database name."""
        base_url = str(self.url).rstrip("/")
        return f"{base_url}/{self.db}"


class _RedisConfig(BaseModel):
    """Configuration for Redis connection."""

    url: AnyUrl = Field(
        ...,
        description="Redis connection URL without database index. ",
    )
    db: int = Field(
        default=0,
        ge=0,
        le=15,
        description="Redis logical database index (0-15 by default).",
    )

    @property
    def connection_string(self) -> str:
        """Return the full Redis connection URI including database index."""
        base_url = str(self.url).rstrip("/")
        return f"{base_url}/{self.db}"


class _RabbitMQConfig(BaseModel):
    """Configuration for RabbitMQ connection and resource naming."""

    url: AnyUrl = Field(
        ...,
        description="AMQP connection URL without virtual host. ",
    )
    vhost: str = Field(
        default="/",
        description="RabbitMQ virtual host (vhost) name.",
    )
    prefix: str = Field(
        default="",
        description="Optional prefix applied to all RabbitMQ resources — ",
    )

    @property
    def amqp_url(self) -> str:
        """Return full AMQP connection URL including virtual host."""
        vhost_part = f"/{self.vhost.lstrip('/')}" if self.vhost else "/"
        return f"{self.url}{vhost_part}"


class DatabaseConfig(BaseSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__", env_nested_max_split=1)

    mongo: _MongoConfig = Field(
        default_factory=_MongoConfig,  # type: ignore
        description="MongoDB configuration for application data storage",
    )


class CeleryConfig(BaseSettings):
    """Celery configuration supporting MongoDB, Redis, or RabbitMQ backends/brokers."""

    model_config = SettingsConfigDict(env_prefix="CELERY_", env_nested_delimiter="__")
    enabled: bool = Field(
        default=False, description="Flag to enable or disable Celery integration."
    )
    backend: Optional[Union[_MongoConfig, _RedisConfig]] = Field(
        default=None,
        description="Celery result backend configuration (Redis or MongoDB).",
    )
    broker: Optional[Union[_RabbitMQConfig, _RedisConfig]] = Field(
        default=None,
        description="Celery message broker configuration (RabbitMQ or Redis).",
    )

    @property
    def is_rabbitmq_broker(self) -> bool:
        """Check if the configured broker is RabbitMQ."""
        return isinstance(self.broker, _RabbitMQConfig)

    @property
    def is_redis_broker(self) -> bool:
        """Check if the configured broker is Redis."""
        return isinstance(self.broker, _RedisConfig)

    @property
    def is_mongo_backend(self) -> bool:
        """Check if the configured backend is MongoDB."""
        return isinstance(self.backend, _MongoConfig)

    @property
    def is_redis_backend(self) -> bool:
        """Check if the configured backend is Redis."""
        return isinstance(self.backend, _RedisConfig)


@lru_cache()
def get_celery_config() -> CeleryConfig:
    """Returns cached Celery config loaded from environment variables."""
    return CeleryConfig()  # type: ignore


class LogConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LOG_")

    level: str = Field(
        default="INFO",
        description="Logging level (e.g., DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    file_log: bool = Field(
        default=False,
        description="Enable or disable logging to file. If true, logs will also be written to the file_path",
    )
    file_path: Optional[str] = Field(
        default=None,
        description="Path to the log file if file_log is enabled (e.g., logs/app.log)",
    )
    debug_format: str = Field(
        default="%(levelname)s: %(asctime)s - %(name)s:%(lineno)d — %(message)s",
        description="Log format string used for DEBUG level messages, includes line numbers",
    )
    normal_format: str = Field(
        default="%(levelname)s: %(asctime)s - %(name)s — %(message)s",
        description="Log format string used for all non-DEBUG level messages",
    )


@lru_cache()
def get_log_config() -> LogConfig:
    """Returns cached log config loaded from environment variables."""
    return LogConfig()


class CacheConfig(BaseSettings):
    """Application cache configuration supporting Redis and DiskCache."""

    model_config = SettingsConfigDict(
        env_prefix="CACHE_",
        env_nested_delimiter="__",
    )

    default_ttl: int = Field(
        default=86400,  # 24 hours
        description="Default time-to-live (TTL) for cached items in seconds.",
    )

    redis_enabled: bool = Field(
        default=False,
        description="Indicates whether Redis caching is enabled for the application.",
    )
    redis: Optional[_RedisConfig] = Field(
        default=None,
        description="Redis configuration including URL and DB index.",
    )

    diskcache_directory: str = Field(
        default=".cache",
        description="Directory path for storing DiskCache data (e.g., .cache).",
    )
    diskcache_size_limit: int = Field(
        default=209_715_200,  # 200 MB
        description="Maximum size limit (in bytes) for DiskCache storage.",
    )

    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)

        # Disable Redis if enabled but redis config is missing
        if self.redis_enabled and not self.redis:
            print(
                "Redis disabled: 'redis_enabled' was True but no Redis configuration was provided."
            )
            self.redis_enabled = False


@lru_cache()
def get_cache_config() -> CacheConfig:
    """
    Load and return cache config from environment variables.

    This function is cached to ensure config are only loaded once
    during the application's lifecycle.
    """
    return CacheConfig()


class SmsConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SMS_")

    url: str = Field(
        default="http://sms.ptechonline.com/",
        description="SMS API endpoint URL used to send messages.",
    )
    user_name: str = Field(
        default="contact@ptech.net.inHP",
        description="Username for authenticating with the SMS service provider.",
    )
    sender_name: str = Field(
        default="PTECHO",
        description="Sender name or ID that will appear in the SMS messages.",
    )
    api_key: Optional[str] = Field(
        default="3367ccd8-b2fa-4f25-a107-3996c5d5f6b3",
        description="API key used for authenticating requests to the SMS service.",
    )

    class Templates:
        """Predefined SMS templates with constants and rendering utility."""

        OTP: str = "OTP"
        FORGOT: str = "FORGOT"

        _TEMPLATES: dict[str, str] = {
            OTP: (
                "Your account password/profile verification code for the Drawfix app is: {code}. "
                "Powered by PTECH."
            ),
            FORGOT: (
                "Hello {name}, it appears you're requesting a password change in the Drawfix app. "
                "Your verification code is: {code}. Powered by PTECH."
            ),
        }

        @classmethod
        def render(cls, template_name: str, **kwargs) -> str:
            """
            Renders an SMS message using the given template and placeholders.

            Args:
                template_name: The constant string name of the template (e.g., SmsTemplates.OTP).
                **kwargs: Keyword arguments required by the template placeholders.

            Returns:
                A formatted SMS string.

            Raises:
                ValueError: If the template does not exist or a required placeholder is missing.
            """
            if template_name not in cls._TEMPLATES:
                raise ValueError(f"Template '{template_name}' is not defined.")

            try:
                return cls._TEMPLATES[template_name].format(**kwargs)
            except KeyError as e:
                raise ValueError(f"Missing placeholder value for: {e.args[0]}")


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="")

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._default_greeting_template = (None, None)

    env: str = Field(
        default="development",
        description="App environment: development, staging, or production.",
    )

    cors_origins: List[str] = Field(
        default_factory=list, description="Allowed CORS origins (comma-separated)."
    )

    project_name: str = Field("Python API Starter", description="Name of project")
    email_domain: str = Field(
        default="babylearn.in", description="Default email domain for the application."
    )

    mixpanel_enabled: bool = Field(
        default=False, description="Indicates whether Mixpanel integration is enabled."
    )
    mixpanel_token: Optional[str] = Field(
        default=None, description="API token used to authenticate with Mixpanel."
    )

    @property
    def is_production(self) -> bool:
        if self.env == "production":
            return True
        return False


@lru_cache()
def get_app_config() -> AppConfig:
    """
    Load and return application config from environment variables.

    This function is cached to ensure that the config is initialized
    only once during the application's lifecycle, improving performance
    and ensuring consistent configuration access.
    """
    return AppConfig()


class ZegoCloudConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ZEGO_")

    app_id: str = Field(
        ...,
        description="Zego Cloud application ID used for authentication and API access.",
    )
    app_sign: str = Field(
        ...,
        description="Zego Cloud application sign key used for secure communication.",
    )
    server_secret: str = Field(
        ...,
        description="Zego Cloud server secret key used for secure communication.",
    )


class PubSubConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PUBSUB_", env_nested_delimiter="__")

    redis: Optional[_RedisConfig] = Field(
        default=None,
        description="Redis configuration for pub/sub messaging.",
    )
    max_restarts_limit: int = Field(
        default=10,
        description="Maximum number of restarts for the pub/sub listener on failure.",
    )


class FirebaseConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FCM_")

    service_json_path: str = Field(
        ...,
        description="Path to the Firebase service account JSON file.",
    )
    project_id: str = Field(
        ...,
        description="Firebase project ID associated with the service account.",
    )
    batch_size: int = Field(
        default=500,
        description="Number of messages to send in a single batch to FCM.",
    )


class WalletConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WALLET_")

    payout_threshold_enabled: bool = Field(
        default=True,
        description="Flag to enable or disable payout threshold for users.",
    )
    payout_threshold_amount: float = Field(
        default=1000.0,
        description="Minimum amount required in wallet to initiate a payout.",
    )
    earning_coin_exchange_rate: float = Field(
        default=45.0,
        description="Exchange rate for converting earnings to currency.",
    )


class ExpertConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EXPERT_")

    call_rate_per_minute: int = Field(
        default=60,
        description="Default call rate per minute for experts in coins.",
    )
    earning_rate_per_minute: int = Field(
        default=45,
        description="Default earning rate per minute for experts in coins.",
    )
    outgoing_seconds_limit: int = Field(
        default=300,
        description="Maximum duration for outgoing calls in seconds.",
    )
