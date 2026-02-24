from typing import Dict, List, Optional, Any
from json import dumps as json_dumps, loads as json_loads
from pydantic import BaseModel, Field, ConfigDict
from starlette.authentication import BaseUser
from .enums import Platform, AuthProvider
from ..core.base import UniqueId
from ..core.utils import json_default, json_object_hook


class RequestContext(BaseModel):
    """Stores metadata about the client making the API request."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    ip_address: str = Field(default="0.0.0.0", description="Client IP address")
    is_production: bool = Field(
        default=False, description="Whether running in production"
    )
    platform: Platform = Field(default=Platform.COMMON, description="Client platform")
    client_version: Optional[str] = Field(
        default=None, description="Client app version"
    )
    device_type: Optional[str] = Field(default=None, description="Device type")
    os_name: Optional[str] = Field(default=None, description="Operating system name")
    os_version: Optional[str] = Field(
        default=None, description="Operating system version"
    )
    browser_name: Optional[str] = Field(default=None, description="Browser name")
    browser_version: Optional[str] = Field(default=None, description="Browser version")
    user_agent: Optional[str] = Field(
        default=None, description="Full User-Agent string"
    )
    host_url: Optional[str] = Field(default=None, description="Host or domain URL")
    package_name: Optional[str] = Field(
        default=None, description="App package/bundle ID"
    )
    device_id: Optional[UniqueId] = Field(
        default=None, description="Unique device identifier"
    )
    language_id: Optional[UniqueId] = Field(
        default=None, description="User's selected language ID"
    )


class UserContext(BaseUser):
    """Authenticated user's identity and access context."""

    def __init__(self, data: Optional[Dict[str, Any]] = None):
        # If framework calls without params → create empty data store
        self._data: Dict[str, Any] = dict(data or {})

        # sensitive private attributes
        self._apikey_key: Optional[str] = None
        self._apikey_secret: Optional[str] = None

    # region Internal helpers
    def _require(self, key: str, default: Any = None) -> Any:
        if key in self._data:
            return self._data[key]
        if default is not None:
            return default
        raise KeyError(f"Missing required field in UserContext: '{key}'")

    def _optional(self, key: str) -> Any:
        return self._data.get(key)

    def _set(self, key: str, value: Any) -> None:
        self._data[key] = value

    # endregion

    # region User properties & methods
    @property
    def id(self) -> UniqueId:
        return self._require("id")

    @property
    def expert_id(self) -> Optional[UniqueId]:
        return self._optional("expert_id")

    @expert_id.setter
    def expert_id(self, value: UniqueId) -> None:
        self._set("expert_id", value)

    @property
    def is_expert(self) -> bool:
        expert_id = self._data.get("expert_id")
        return expert_id is not None

    @property
    def username(self) -> str:
        return self._require("username")

    @property
    def first_name(self) -> str:
        return self._require("first_name")

    @property
    def last_name(self) -> Optional[str]:
        return self._optional("last_name")

    @property
    def display_name(self) -> str:
        return self._require("display_name", self.first_name)

    @display_name.setter
    def display_name(self, name: str) -> None:
        self._set("display_name", name)

    @property
    def email_id(self) -> Optional[str]:
        return self._optional("email_id")

    @property
    def dialcode(self) -> Optional[str]:
        return self._optional("dialcode")

    @property
    def phone_number(self) -> Optional[str]:
        return self._optional("phone_number")

    def get_phone_number(
        self, include_symbol: bool = False, include_dialcode: bool = True
    ) -> Optional[str]:
        if not include_dialcode or not self.dialcode:
            return self.phone_number

        dial = self.dialcode if include_symbol else self.dialcode.lstrip("+")
        return f"{dial}{self.phone_number}"

    # endregion

    # region Login properties
    @property
    def login_id(self) -> Optional[UniqueId]:
        return self._optional("login_id")

    @login_id.setter
    def login_id(self, value: UniqueId) -> None:
        self._set("login_id", value)

    @property
    def provider(self) -> Optional[AuthProvider]:
        return self._optional("provider")

    @provider.setter
    def provider(self, value: AuthProvider) -> None:
        self._set("provider", value)

    @property
    def provider_key(self) -> Optional[str]:
        return self._optional("provider_key")

    @provider_key.setter
    def provider_key(self, value: str) -> None:
        self._set("provider_key", value)

    # endregion

    # region API key properties & methods
    @property
    def apikey_id(self) -> Optional[UniqueId]:
        return self._optional("apikey_id")

    @apikey_id.setter
    def apikey_id(self, value: UniqueId) -> None:
        self._set("apikey_id", value)

    @property
    def apikey_key(self) -> Optional[str]:
        return self._apikey_key

    @property
    def apikey_secret(self) -> Optional[str]:
        return self._apikey_secret

    def set_apikey_details(self, key: str, secret: str) -> None:
        self._apikey_key = key
        self._apikey_secret = secret

    # endregion

    # region Authentication properties

    @property
    def identity(self) -> str:
        return str(self.id)

    @property
    def permissions(self) -> List[str]:
        return self._require("permissions", [])

    @property
    def is_guest(self) -> bool:
        return bool(self._require("is_guest", False))

    @property
    def is_system(self) -> bool:
        return bool(self._require("is_system", False))

    @property
    def is_authenticated(self) -> bool:
        user_id = self._data.get("id")
        if not user_id:
            return False

        return (
            self._data.get("login_id") is not None
            or self._data.get("apikey_id") is not None
        )

    # endregion

    # region Serialization methods
    def __getstate__(self):
        return self._data.copy()

    def __setstate__(self, state):
        self._data = state
        self._apikey_key = None
        self._apikey_secret = None

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)

    def to_json(self) -> str:
        return json_dumps(self._data, default=json_default)

    @staticmethod
    def from_json(payload: str) -> "UserContext":
        data = json_loads(payload, object_hook=json_object_hook)
        return UserContext(data)

    # endregion

    # region Static factory methods
    @staticmethod
    def guest_context() -> "UserContext":
        return UserContext(
            {
                "id": UniqueId("671234567890abcdef12345a"),
                "login_id": UniqueId("671234567890abcdef12345a"),
                "username": "guest.user",
                "provider": AuthProvider.DEFAULT,
                "provider_key": "guest.user",
                "first_name": "Guest",
                "last_name": "User",
                "email_id": "guest@drawfix.in",
                "is_guest": True,
                "is_system": False,
                "permissions": [],
            }
        )

    @staticmethod
    def bgtask_context() -> "UserContext":
        return UserContext(
            {
                "id": UniqueId("671234567890abcdef123458"),
                "login_id": UniqueId("671234567890abcdef123458"),
                "username": "background.job",
                "provider": AuthProvider.DEFAULT,
                "provider_key": "background.job",
                "first_name": "Background",
                "last_name": "Job",
                "email_id": "jobs@drawfix.in",
                "is_guest": False,
                "is_system": True,
                "permissions": [],
            }
        )

    # endregion
