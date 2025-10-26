from typing import List, Optional
from dataclasses import dataclass, field
from dataclasses_json import dataclass_json
from starlette.authentication import BaseUser
from ..enums.common import ApiClient, AuthProvider


@dataclass_json
@dataclass
class RequestContext:
    """Stores metadata about the client making the API request.

    This context includes information such as:
    - IP address of the client
    - Device, OS, and browser details
    - App version, package name, and device ID (for mobile clients)
    - User agent and host info

    Typically extracted from request headers and injected via middleware.
    Useful for logging, analytics, conditional logic, and feature flags.
    """

    ip_address: str
    is_production: bool = False
    api_client: ApiClient = ApiClient.UNKNOWN
    client_version: Optional[str] = None
    device_type: Optional[str] = None
    os_name: Optional[str] = None
    os_version: Optional[str] = None
    browser_name: Optional[str] = None
    browser_version: Optional[str] = None
    user_agent: Optional[str] = None
    host_url: Optional[str] = None
    device_id: Optional[str] = None
    package_name: Optional[str] = None
    language_id: Optional[str] = None


@dataclass_json
@dataclass
class UserContext(BaseUser):
    """Represents the authenticated user's identity and access context.

    Contains:
    - Core identity fields: user ID, login ID, username, display name
    - Authentication provider information
    - Optional contact details: name, phone number, email
    - Authorization info: user roles and granted permissions

    Typically set after successful authentication and used throughout
    the request lifecycle for logging, authorization, and service-level access control.
    """

    _display_name: Optional[str] = None

    id: Optional[str] = None
    login_id: Optional[str] = None
    username: Optional[str] = None
    provider: Optional[AuthProvider] = None
    provider_key: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    dialcode: Optional[str] = None
    phone_number: Optional[str] = None
    email_id: Optional[str] = None
    roles: List[str] = field(default_factory=list)
    permissions: List[str] = field(default_factory=list)

    @property
    def is_authenticated(self) -> bool:
        if self.id and self.login_id:
            return True
        return False

    @property
    def display_name(self) -> str:
        return self._display_name or ""

    @display_name.setter
    def display_name(self, name: str) -> None:
        self._display_name = name

    @property
    def identity(self) -> str:
        return str(self.id)

    def get_phone_number(
        self, include_symbol: bool = False, include_dialcode: bool = True
    ) -> Optional[str]:
        if not include_dialcode or not self.dialcode:
            return self.phone_number

        dialcode = self.dialcode if include_symbol else self.dialcode.lstrip("+")
        return f"{dialcode}{self.phone_number}"

    def load_tasks_ctx(self) -> None:
        self.id = "6828642e5ac6ef83cc6d8036"
        self.login_id = "6828657af874cdd6cfedd7bd"
        self.username = "backgroundtask"
        self.first_name = "Background"
        self.last_name = "Task"
        self.email_id = "backgroundtask@drawfix.in"
        self.provider = AuthProvider.DEFAULT
        self.provider_key = "backgroundtask@drawfix.in"
