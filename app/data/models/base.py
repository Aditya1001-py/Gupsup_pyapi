from enum import Enum
from datetime import datetime, timezone
from typing import Any, Dict, Optional, TypeVar
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_pascal, to_snake
from ...schemas.context import RequestContext
from ...core.utils import parse_bool, parse_int, parse_float, parse_datetime
from ...core.base import UniqueId
from ...schemas.enums import ApiClient

ENTITYID = TypeVar("ENTITYID")
REGISTERED_ENTITIES: set[type] = set()


class _AliasGenerator:
    def __init__(self, validation_alias, serialization_alias):
        self.validation_alias = validation_alias
        self.serialization_alias = serialization_alias

    def __call__(self, string: str) -> str:
        return self.serialization_alias(string)


class EntityBaseModel(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True,
        populate_by_name=True,
        validate_default=True,
        alias_generator=_AliasGenerator(
            validation_alias=to_snake,
            serialization_alias=to_pascal,
        ),
    )

    def model_dump(self, **kwargs) -> Dict[str, Any]:
        by_alias = kwargs.pop("by_alias", True)
        exclude_none = kwargs.pop("exclude_none", True)
        return super().model_dump(
            **kwargs, by_alias=by_alias, exclude_none=exclude_none
        )


class BaseEntity(EntityBaseModel):
    """Base model for entity."""

    __collection__: str = ""

    id: Optional[UniqueId] = Field(
        default=None, alias="_id", description="Unique identifier for the entity."
    )

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls is BaseEntity or cls.__dict__.get("__abstract__", False):
            return
        REGISTERED_ENTITIES.add(cls)

    class Fields:
        ID = "_id"


class AuditableEntity(EntityBaseModel):
    """Base entity with audit fields for tracking creation and modification."""

    __abstract__ = True

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the entity was created.",
    )
    created_by: UniqueId = Field(
        ..., description="ObjectId of the user who created this entity."
    )
    updated_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the entity was last updated."
    )
    updated_by: Optional[UniqueId] = Field(
        default=None, description="ObjectId of the user who last updated this entity."
    )

    class F:
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        UPDATED_AT = "UpdatedAt"
        UPDATED_BY = "UpdatedBy"



class SoftDeletedEntity(BaseEntity):
    __abstract__ = True

    deleted: bool = Field(
        default=False,
        description="Marks the entity as soft-deleted without removing it from the database.",
    )

    class Fields(BaseEntity.Fields):
        DELETED = "Deleted"


class ExtendedAttributeType(Enum):
    """Enum representing the type of extended attribute."""

    Unknown = 0
    Decimal = 100
    Text = 101
    Datetime = 102
    Json = 103
    Boolean = 104
    Integer = 105


class BaseExtendedAttribute(BaseEntity):
    """Base model for extended attributes."""

    __abstract__ = True

    type_id: int = Field(default=ExtendedAttributeType.Unknown.value)
    entity_id: UniqueId = Field(
        ..., description="The entity ID associated with this attribute"
    )
    key: str = Field(..., description="The key for the attribute")
    decimal: Optional[float] = Field(
        default=None, description="Decimal value, if applicable"
    )
    text: Optional[str] = Field(default=None, description="Text value, if applicable")
    date_time: Optional[datetime] = Field(
        default=None, description="DateTime value as a Unix timestamp, if applicable"
    )
    json_val: Optional[str] = Field(
        default=None, alias="Json", description="JSON value, if applicable"
    )
    boolean: Optional[bool] = Field(
        default=None, description="Boolean value, if applicable"
    )
    integer: Optional[int] = Field(
        default=None, description="Integer value, if applicable"
    )
    external_id: Optional[str] = Field(
        default=None, description="External ID, if applicable"
    )
    group: Optional[str] = Field(default=None, description="Group name, if applicable")
    description: Optional[str] = Field(
        default=None, description="Description of the attribute, if applicable"
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the attribute was created.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if the attribute is active"
    )
    is_readonly: bool = Field(
        default=False, description="Indicates if the attribute is read-only"
    )

    @property
    def attribute_type(self) -> ExtendedAttributeType:
        return ExtendedAttributeType(self.type_id)

    @attribute_type.setter
    def attribute_type(self, type: ExtendedAttributeType):
        self.type_id = type.value

    class Fields(BaseEntity.Fields):
        TYPE_ID = "TypeId"
        ENTITY_ID = "EntityId"
        KEY = "Key"
        DECIMAL = "Decimal"
        TEXT = "Text"
        DATE_TIME = "DateTime"
        JSON_VAL = "Json"
        BOOLEAN = "Boolean"
        INTEGER = "Integer"
        EXTERNAL_ID = "ExternalId"
        GROUP = "Group"
        DESCRIPTION = "Description"
        CREATED_AT = "CreatedAt"
        IS_ACTIVE = "IsActive"
        IS_READONLY = "IsReadOnly"

    @staticmethod
    def get_prop_name(t: ExtendedAttributeType) -> str:
        match t:
            case ExtendedAttributeType.Boolean:
                return BaseExtendedAttribute.Fields.BOOLEAN
            case ExtendedAttributeType.Integer:
                return BaseExtendedAttribute.Fields.INTEGER
            case ExtendedAttributeType.Decimal:
                return BaseExtendedAttribute.Fields.DECIMAL
            case ExtendedAttributeType.Datetime:
                return BaseExtendedAttribute.Fields.DATE_TIME

        return BaseExtendedAttribute.Fields.TEXT

    @staticmethod
    def set_prop_value(
        obj: "BaseExtendedAttribute", t: ExtendedAttributeType, value: Any
    ) -> "BaseExtendedAttribute":
        try:
            etype = t if isinstance(t, ExtendedAttributeType) else ExtendedAttributeType(t)
        except ValueError:
            raise ValueError(f"Invalid extended attribute type: {t}")

        match etype:
            case ExtendedAttributeType.Boolean:
                obj.boolean = parse_bool(value)
            case ExtendedAttributeType.Integer:
                obj.integer = parse_int(value)
            case ExtendedAttributeType.Decimal:
                obj.decimal = parse_float(value)
            case ExtendedAttributeType.Datetime:
                obj.date_time = parse_datetime(value)
            case ExtendedAttributeType.Text:
                obj.text = str(value)
            case _:
                raise ValueError(f"Unsupported ExtendedAttributeType: {etype}")

        return obj


class RemoteEnvironment(EntityBaseModel):
    """Represents the client's environment details for context and tracking."""

    is_production: bool = Field(
        default=False, description="True if in production, else False."
    )
    ip_address: str = Field(..., description="IP Address of request client.")
    api_client_id: int = Field(
        default=ApiClient.UNKNOWN,
        description="Type of API client (e.g., Web, Mobile).",
    )
    client_version: Optional[str] = Field(
        default=None, description="Request client version (e.g., App Version)."
    )
    device_type: Optional[str] = Field(
        default=None, description="Client device type (e.g., Mobile, Desktop)."
    )
    os_name: Optional[str] = Field(
        default=None, description="Operating system name (e.g., Android, iOS)."
    )
    os_version: Optional[str] = Field(
        default=None, description="Operating system name (e.g., Android, iOS)."
    )
    browser_name: Optional[str] = Field(
        default=None, description="Browser name (e.g., Chrome, Safari)."
    )
    browser_version: Optional[str] = Field(default=None, description="Browser version.")
    user_agent: Optional[str] = Field(
        default=None, description="Full user agent string."
    )
    host_url: Optional[str] = Field(default=None, description="Host URL of the client.")
    device_id: Optional[UniqueId] = Field(
        default=None, description="Unique device identifier."
    )
    package_name: Optional[str] = Field(
        default=None, description="App package name (e.g., com.example.app)."
    )
    language_id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier for the language."
    )

    @property
    def api_client(self) -> ApiClient:
        return ApiClient(self.api_client_id)

    @api_client.setter
    def api_client(self, client: ApiClient):
        self.api_client_id = int(client.value)

    @staticmethod
    def from_context(ctx: RequestContext) -> "RemoteEnvironment":
        return RemoteEnvironment(
            is_production=ctx.is_production,
            ip_address=ctx.ip_address,
            api_client_id=ctx.api_client.value if ctx.api_client else ApiClient.UNKNOWN.value,
            client_version=ctx.client_version,
            device_type=ctx.device_type,
            os_name=ctx.os_name,
            os_version=ctx.os_version,
            browser_name=ctx.browser_name,
            browser_version=ctx.browser_version,
            device_id=ctx.device_id,
            package_name=ctx.package_name,
        )

    class Fields:
        IS_PRODUCTION = "IsProduction"
        IP_ADDRESS = "IpAddress"
        API_CLIENT_ID = "ApiClientId"
        CLIENT_VERSION = "ClientVersion"
        DEVICE_TYPE = "DeviceType"
        OS_NAME = "OsName"
        BROWSER_NAME = "BrowserName"
        BROWSER_VERSION = "BrowserVersion"
        USER_AGENT = "UserAgent"
        HOST_URL = "HostUrl"
        DEVICE_ID = "DeviceId"
        PACKAGE_NAME = "PackageName"

class CampaignTrackingModel(EntityBaseModel):
    """Model representing campaign tracking parameters."""

    source: str = Field(
        ..., max_length=255, description="Traffic source, e.g., google, newsletter"
    )
    medium: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Marketing medium, e.g., cpc, email, social",
    )
    campaign: Optional[str] = Field(
        default=None, max_length=255, description="Name of the campaign"
    )
    term: Optional[str] = Field(
        default=None, max_length=255, description="Paid search keyword (if applicable)"
    )
    content: Optional[str] = Field(
        default=None, max_length=255, description="Ad variation or link identifier"
    )
    fbclid: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Facebook Click Identifier (if applicable)",
    )
    gclid: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Google Click Identifier (if applicable)",
    )
    referral: Optional[str] = Field(
        default=None, max_length=2083, description="Referrer URL (if applicable)"
    )

    def generate_tracked_url(self, base_url: str) -> str:
        """
        Builds a complete URL string with all tracking parameters appended.
        """
        params = {
            "utm_source": self.source,
            "utm_medium": self.medium,
            "utm_campaign": self.campaign,
            "utm_term": self.term,
            "utm_content": self.content,
            "fbclid": self.fbclid,
            "gclid": self.gclid,
            "referral": self.referral,
        }
        query = "&".join(f"{k}={v}" for k, v in params.items() if v is not None)
        return f"{base_url}?{query}"