from os import getenv
from pathlib import Path
from dotenv import load_dotenv
from functools import lru_cache
from pydantic import Field, BaseModel, AnyUrl
from typing import Any, List, Optional
from random import choice as random_choice
from datetime import datetime, timedelta, timezone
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
        ..., description="The authentication key for accessing Bunny.net CDN"
    )
    endpoint: str = Field(
        ..., description="The CDN endpoint base URL for serving content"
    )
    enabled_signed_url: bool = Field(
        default=False,
        description="Enable signed URLs for secure and time-limited CDN access",
    )


class BunnyConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BUNNY_")

    name : Optional[str] = None
    password : Optional[str] = None


    pvt_storage: Optional[_BunnyStorageConfig] = None

    pvt_cdn: Optional[_BunnyCDNConfig] = None

    storage: Optional[_BunnyStorageConfig] = None

    cdn: Optional[_BunnyCDNConfig] = None


class JWTConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JWT_")

    algorithm: str = Field(
        default="HS256",
        description="Algorithm used to sign the JWT tokens (e.g., HS256, RS256)",
    )
    secret: str = Field(
        default="66f3c25dac08200a04cb6ce6",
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
    url: AnyUrl = Field(..., description="MongoDB connection URI")

    db: str = Field(..., description="MongoDB database name")


class DatabaseConfig(BaseSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__", env_nested_max_split=1)

    mongo: Optional[_MongoConfig] = None


class CeleryConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CELERY_",
    )

    mongo_url: str = Field(
        ..., description="MongoDB connection URI for the Celery backend"
    )
    mongo_db: str = Field(
        ..., description="MongoDB database name for the Celery backend"
    )
    rabbitmq_url: str = Field(
        ..., description="RabbitMQ broker connection URL for Celery"
    )
    rabbitmq_prefix: str = Field(
        "celery.", description="Prefix for RabbitMQ queue names"
    )


@lru_cache()
def get_celery_config() -> CeleryConfig:
    """eturns cached Celery settings loaded from environment variables."""
    return CeleryConfig()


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


@lru_cache()
def get_log_config() -> LogConfig:
    """Returns cached log settings loaded from environment variables."""
    return LogConfig()


class CacheConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CACHE_")

    default_ttl: int = Field(
        default=86400,  # 60 Min
        description="Default time-to-live (TTL) for cached items in seconds.",
    )
    redis_enabled: bool = Field(
        default=False,
        description="Indicates whether Redis caching is enabled for the application.",
    )
    redis_url: Optional[str] = Field(
        default=None, description="Redis connection URL (e.g., redis://localhost:6379)"
    )
    redis_db: Optional[int] = Field(
        default=None, description="Redis database number to use (e.g., 0)"
    )
    diskcache_directory: str = Field(
        default=".cache",
        description="Directory path for storing DiskCache data (e.g., .cache)",
    )
    diskcache_size_limit: int = Field(
        default=209715200,  # 200 MB
        description="Maximum size limit (in bytes) for DiskCache storage",
    )

    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)

        # Assign default redis_db if URL is given but DB not set
        if self.redis_url and self.redis_db is None:
            self.redis_db = 0

        # Disable redis if enabled but no redis_url is set
        if self.redis_enabled and not self.redis_url:
            print(
                "Redis disabled: 'redis_enabled' was True but no 'redis_url' was provided."
            )
            self.redis_enabled = False


@lru_cache()
def get_cache_config() -> CacheConfig:
    """
    Load and return cache settings from environment variables.

    This function is cached to ensure settings are only loaded once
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


class Settings(BaseSettings):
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
    cors_headers: List[str] = Field(default_factory=list, description="")

    project_name: str = Field("DrawFix RestApi", description="Name of project")

    default_language_id: str = Field(
        default="685bb410cf767c743191b2c1",
        description="Default language ID used for fallback localization",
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

    @property
    def default_greeting_template(self) -> Optional[Any]:
        _expire, _dict = self._default_greeting_template
        if not _expire or datetime.now(timezone.utc) > _expire:
            return None
        return _dict

    def set_default_greeting_template(self, value: Any) -> None:
        if not value:
            raise ValueError("Value must be a non-empty dictionary.")
        dtnow = datetime.now(timezone.utc)
        self._default_greeting_template = (dtnow + timedelta(days=1), value)

    @property
    def remove_bgcolors(self) -> List[str]:
        return [
            "#FFFFFF",  # White
            "#F0F0F0",  # Light Gray
            "#333333",  # Dark Gray
            "#000000",  # Black
            "#E3F2FD",  # Pale Blue
            "#E0F7FA",  # Mint Green
            "#EDE7F6",  # Lavender
            "#FFF3E0",  # Peach
            "#FFEB3B",  # Bright Yellow
            "#00BCD4",  # Cyan
            "#E91E63",  # Magenta
            "#FF5722",  # Orange
        ]

    def get_removebg_color(self, index: Optional[int] = None) -> str:
        if not index or len(self.remove_bgcolors) < (index - 1):
            return random_choice(self.remove_bgcolors)

        return self.remove_bgcolors[index]


@lru_cache()
def get_settings() -> Settings:
    """
    Load and return application settings from environment variables.

    This function is cached to ensure that the settings are initialized
    only once during the application's lifecycle, improving performance
    and ensuring consistent configuration access.
    """
    return Settings()

class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="")

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._default_greeting_template = (None, None)

    env: str = Field(
        default="development",
        description="App environment: development, staging, or production.",
    )

    deployment: str = Field(
        default="fastapi,websocket",
        description="Deployment mode: 'all' (API + WebSocket), 'fastapi' (API only), 'websocket' (WebSocket only)",
    )

    cors_origins: List[str] = Field(
        default_factory=list, description="Allowed CORS origins (comma-separated)."
    )

    project_name: str = Field("Python API Starter", description="Name of project")
    email_domain: str = Field(
        default="mitroclub.in", description="Default email domain for the application."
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

    @property
    def deployments(self) -> List[str]:
        """Returns a list of deployment modes from the deployment string."""
        return [mode.strip().lower() for mode in self.deployment.split(",")]

    @property
    def is_websocket_listener_enabled(self) -> bool:
        """Check if WebSocket listener should be started based on deployment mode."""
        return "websocket" in self.deployments

    @property
    def is_fastapi_enabled(self) -> bool:
        """Check if FastAPI routes should be mounted based on deployment mode."""
        return "fastapi" in self.deployments

    @property
    def is_celery_enabled(self) -> bool:
        """Check if Celery should be enabled based on deployment mode."""
        return "celery" in self.deployments

    @property
    def is_celery_beat_enabled(self) -> bool:
        """Check if Celery Beat should be enabled based on deployment mode."""
        return "celerybeat" in self.deployments

    @property
    def is_celery_flower_enabled(self) -> bool:
        """Check if Celery Flower should be enabled based on deployment mode."""
        return "celeryflower" in self.deployments


@lru_cache()
def get_app_config() -> AppConfig:
    """
    Load and return application config from environment variables.

    This function is cached to ensure that the config is initialized
    only once during the application's lifecycle, improving performance
    and ensuring consistent configuration access.
    """
    return AppConfig()
