from enum import Enum
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Type
from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_pascal, to_snake
from ...schemas.enums import Platform
from ...schemas.context import RequestContext
from ...schemas.base import CampaignTrackingModel
from ...core.base import UniqueId
from ...core.utils import (
    parse_bool,
    parse_int,
    parse_float,
    parse_datetime,
)


REGISTERED_ENTITIES: set[Type] = set()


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
        arbitrary_types_allowed=True,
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
        default=None,
        alias="_id",
        description="Unique MongoDB ObjectId identifier for the entity.",
    )

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls is BaseEntity or cls.__dict__.get("__abstract__", False):
            return
        REGISTERED_ENTITIES.add(cls)

    class F:
        """Constant mappings for database field names (used for serialization or ORM mapping)."""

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
    """Base entity with soft delete capability."""

    __abstract__ = True

    deleted: bool = Field(
        default=False,
        description="Marks the entity as soft-deleted without removing it from the database.",
    )

    class F(BaseEntity.F):
        DELETED = "Deleted"


class ExtendedAttributeType(Enum):
    """
    Enum representing the type of extended attribute.

    Defines the type of value that an extended attribute can store.
    This allows flexible storage of text, numeric, boolean, and datetime
    values within a unified attribute model.

    Attributes:
        UNKNOWN (int): Default or undefined type.
        DECIMAL (int): Floating-point numeric value.
        TEXT (int): String or textual value.
        DATETIME (int): Date/time value (UTC).
        JSON (int): Structured JSON value.
        BOOLEAN (int): True/false value.
        INTEGER (int): Whole-number value.
        KEYVALUE (int): Key-value pair ([string], [Any]).
        DOCID (int): Document ObjectId reference.
    """

    UNKNOWN = 0  # Default or undefined type
    DECIMAL = 100  # Floating-point numeric value
    TEXT = 101  # String or textual value
    DATETIME = 102  # Date/time value (UTC)
    JSON = 103  # Structured JSON value
    BOOLEAN = 104  # True/false value
    INTEGER = 105  # Whole-number value
    KEYVALUE = 106  # Key-value pair ([string], [Any])
    DOCID = 107  # Document ObjectId reference


class BaseExtendedAttribute(BaseEntity):
    """
    Base model for representing extended or custom attributes associated with any entity.

    This model provides a flexible structure to store additional metadata
    (key-value pairs) of various data types such as text, integer, decimal,
    datetime, boolean, or JSON. Each attribute is tied to an entity through
    its `entity_id`.
    """

    __abstract__ = True

    type_id: int = Field(
        default=ExtendedAttributeType.UNKNOWN.value,
        description="Numeric type identifier corresponding to `ExtendedAttributeType`.",
    )
    entity_id: UniqueId = Field(
        ...,
        description="The unique MongoDB ObjectId of the entity this attribute is associated with.",
    )
    platform_id: Optional[int] = Field(
        default=None,
        description="Optional platform identifier if the attribute is platform-specific.",
    )
    key: str = Field(
        ...,
        description="Unique key identifying this attribute within the entity context.",
    )
    group: Optional[str] = Field(
        default=None,
        description="Logical grouping name for related attributes (e.g., UI section or category).",
    )
    decimal: Optional[float] = Field(
        default=None, description="Decimal or floating-point value, if applicable."
    )
    text: Optional[str] = Field(
        default=None, description="Text or string value, if applicable."
    )
    date_time: Optional[datetime] = Field(
        default=None, description="Datetime value in UTC, if applicable."
    )
    json_val: Optional[str] = Field(
        default=None, description="Structured JSON string, if applicable."
    )
    boolean: Optional[bool] = Field(
        default=None, description="Boolean (true/false) value, if applicable."
    )
    integer: Optional[int] = Field(
        default=None, description="Integer or whole number value, if applicable."
    )
    key_value: Optional[Dict[str, Any]] = Field(
        default=None, description="Key-value pair dictionary, if applicable."
    )
    doc_id: Optional[UniqueId] = Field(
        default=None,
        description="Optional ObjectId of an associated document, if applicable.",
    )
    description: Optional[str] = Field(
        default=None,
        description="Optional human-readable description of this attribute.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates whether this attribute is active and should be used.",
    )
    is_read_only: bool = Field(
        default=False,
        description="If True, this attribute cannot be modified by the client.",
    )
    external_id: Optional[str] = Field(
        default=None, description="External system reference ID, if applicable."
    )
    extras: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional metadata and configuration data for this attribute.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp indicating when the attribute was created.",
    )

    @property
    def attribute_type(self) -> ExtendedAttributeType:
        """Get the strongly typed enum representing this attribute's data type."""
        return ExtendedAttributeType(self.type_id)

    @attribute_type.setter
    def attribute_type(self, value: ExtendedAttributeType):
        """Set the attribute type using an ExtendedAttributeType enum."""
        self.type_id = value.value

    @property
    def platform(self) -> Optional[Platform]:
        """Get the platform enum corresponding to `platform_id`, if set."""
        return Platform(self.platform_id) if self.platform_id is not None else None

    @platform.setter
    def platform(self, value: Optional[Platform]):
        """Set the platform ID based on a `Platform` enum value."""
        self.platform_id = value.value if value is not None else None

    @staticmethod
    def get_prop_name(attr_type: ExtendedAttributeType) -> str:
        """Return the corresponding property name for a given attribute type."""
        mapping = {
            ExtendedAttributeType.BOOLEAN: BaseExtendedAttribute.F.BOOLEAN,
            ExtendedAttributeType.INTEGER: BaseExtendedAttribute.F.INTEGER,
            ExtendedAttributeType.DECIMAL: BaseExtendedAttribute.F.DECIMAL,
            ExtendedAttributeType.DATETIME: BaseExtendedAttribute.F.DATE_TIME,
            ExtendedAttributeType.JSON: BaseExtendedAttribute.F.JSON_VAL,
            ExtendedAttributeType.KEYVALUE: BaseExtendedAttribute.F.KEYVALUE,
            ExtendedAttributeType.DOCID: BaseExtendedAttribute.F.DOC_ID,
        }
        return mapping.get(attr_type, BaseExtendedAttribute.F.TEXT)

    @staticmethod
    def set_prop_value(
        obj: "BaseExtendedAttribute", attr_type: ExtendedAttributeType, value: Any
    ) -> "BaseExtendedAttribute":
        """Assigns a properly parsed value to the correct property based on attribute type.

        Args:
            obj: The instance of `BaseExtendedAttribute` being updated.
            attr_type: Enum specifying which type of value is being set.
            value: The input value to parse and assign.

        Returns:
            The updated `BaseExtendedAttribute` instance.
        """
        try:
            etype = (
                attr_type
                if isinstance(attr_type, ExtendedAttributeType)
                else ExtendedAttributeType(attr_type)
            )
        except ValueError:
            raise ValueError(f"Invalid extended attribute type: {attr_type}")

        match etype:
            case ExtendedAttributeType.BOOLEAN:
                obj.boolean = parse_bool(value)
            case ExtendedAttributeType.INTEGER:
                obj.integer = parse_int(value)
            case ExtendedAttributeType.DECIMAL:
                obj.decimal = parse_float(value)
            case ExtendedAttributeType.DATETIME:
                obj.date_time = parse_datetime(value)
            case ExtendedAttributeType.JSON:
                obj.json_val = str(value)
            case ExtendedAttributeType.KEYVALUE:
                obj.key_value = value if isinstance(value, dict) else None
            case ExtendedAttributeType.DOCID:
                obj.doc_id = value if isinstance(value, (str, ObjectId)) else None
            case ExtendedAttributeType.TEXT:
                obj.text = str(value)
            case _:
                raise ValueError(f"Unsupported ExtendedAttributeType: {etype}")

        return obj

    class F(BaseEntity.F):
        TYPE_ID = "TypeId"
        ENTITY_ID = "EntityId"
        PLATFORM_ID = "PlatformId"
        KEY = "Key"
        GROUP = "Group"
        DECIMAL = "Decimal"
        TEXT = "Text"
        DATE_TIME = "DateTime"
        JSON_VAL = "Json"
        BOOLEAN = "Boolean"
        INTEGER = "Integer"
        KEYVALUE = "KeyValue"
        DOC_ID = "DocId"
        DESCRIPTION = "Description"
        IS_ACTIVE = "IsActive"
        IS_READ_ONLY = "IsReadOnly"
        EXTERNAL_ID = "ExternalId"
        EXTRAS = "Extras"
        CREATED_AT = "CreatedAt"


class RequestEnvironment(EntityBaseModel):
    """
    Represents contextual information about the client's execution environment.

    This model captures metadata about the client making a request — including
    device, operating system, browser, and platform details. It is primarily used
    for analytics, auditing, debugging, and behavioral tracking to differentiate
    requests originating from various platforms (e.g., web, Android, iOS, or
    system services).
    """

    ip_address: str = Field(..., description="Client's IP address making the request.")
    platform_id: int = Field(
        default=Platform.UNKNOWN.value,
        description="Identifies the client platform (e.g., Android, iOS, Web, Admin).",
    )
    is_production: bool = Field(
        default=False,
        description="Indicates whether the request originated from a production environment.",
    )
    client_version: Optional[str] = Field(
        default=None,
        description="Version of the client making the request (e.g., app version).",
    )
    device_type: Optional[str] = Field(
        default=None,
        description="Type of client device (e.g., Mobile, Desktop, Tablet).",
    )
    os_name: Optional[str] = Field(
        default=None, description="Operating system name (e.g., Android, iOS, Windows)."
    )
    os_version: Optional[str] = Field(
        default=None, description="Operating system version (e.g., 14.4, 13, 12.5)."
    )
    browser_name: Optional[str] = Field(
        default=None, description="Browser name (e.g., Chrome, Safari, Firefox)."
    )
    browser_version: Optional[str] = Field(
        default=None, description="Browser version string (e.g., 121.0.6167.140)."
    )
    user_agent: Optional[str] = Field(
        default=None, description="Full user-agent string of the client."
    )
    host_url: Optional[str] = Field(
        default=None, description="Base URL or domain name of the request origin."
    )
    device_id: Optional[UniqueId] = Field(
        default=None,
        description="Unique hardware or software identifier of the client device.",
    )
    package_name: Optional[str] = Field(
        default=None,
        description="Application package identifier (e.g., com.example.app).",
    )

    @property
    def platform(self) -> Platform:
        """Returns the platform enum corresponding to `platform_id`."""
        return Platform(self.platform_id)

    @platform.setter
    def platform(self, value: Platform):
        """Sets the platform ID based on a `Platform` enum value."""
        self.platform_id = value.value

    @staticmethod
    def from_context(ctx: RequestContext) -> "RequestEnvironment":
        """Creates a `RequestEnvironment` instance using data from a `RequestContext`.

        Args:
            ctx (RequestContext): The context object containing request metadata.

        Returns:
            RequestEnvironment: A new environment instance reflecting the request state.
        """
        return RequestEnvironment(
            ip_address=ctx.ip_address,
            platform_id=ctx.platform.value,
            is_production=ctx.is_production,
            client_version=ctx.client_version,
            device_type=ctx.device_type,
            os_name=ctx.os_name,
            os_version=ctx.os_version,
            browser_name=ctx.browser_name,
            browser_version=ctx.browser_version,
            user_agent=ctx.user_agent,
            host_url=ctx.host_url,
            device_id=ctx.device_id,
            package_name=ctx.package_name,
        )

    class F:
        """Constant mappings for database field names (used for serialization or ORM mapping)."""

        IP_ADDRESS = "IpAddress"
        PLATFORM_ID = "PlatformId"
        IS_PRODUCTION = "IsProduction"
        CLIENT_VERSION = "ClientVersion"
        DEVICE_TYPE = "DeviceType"
        OS_NAME = "OsName"
        OS_VERSION = "OsVersion"
        BROWSER_NAME = "BrowserName"
        BROWSER_VERSION = "BrowserVersion"
        USER_AGENT = "UserAgent"
        HOST_URL = "HostUrl"
        DEVICE_ID = "DeviceId"
        PACKAGE_NAME = "PackageName"


class CampaignTracking(EntityBaseModel):
    """Model representing campaign tracking parameters."""

    source: str = Field(..., description="Traffic source, e.g., google, newsletter")
    medium: Optional[str] = Field(
        default=None, description="Marketing medium, e.g., cpc, email, social"
    )
    campaign: Optional[str] = Field(default=None, description="Name of the campaign")
    term: Optional[str] = Field(
        default=None, description="Paid search keyword (if applicable)"
    )
    content: Optional[str] = Field(
        default=None, description="Ad variation or link identifier"
    )
    fbclid: Optional[str] = Field(
        default=None, description="Facebook Click Identifier (if applicable)"
    )
    gclid: Optional[str] = Field(
        default=None, description="Google Click Identifier (if applicable)"
    )
    referral: Optional[str] = Field(
        default=None, description="Referrer URL (if applicable)"
    )

    @staticmethod
    def from_model(
        model: Optional[CampaignTrackingModel],
    ) -> Optional["CampaignTracking"]:
        """Creates a CampaignTracking instance from a CampaignTrackingModel."""
        if model is None:
            return None

        return CampaignTracking(
            source=model.source,
            medium=model.medium,
            campaign=model.campaign,
            term=model.term,
            content=model.content,
            fbclid=model.fbclid,
            gclid=model.gclid,
            referral=model.referral,
        )

    class F:
        SOURCE = "Source"
        MEDIUM = "Medium"
        CAMPAIGN = "Campaign"
        TERM = "Term"
        CONTENT = "Content"
        FBCLID = "Fbclid"
        GCLID = "Gclid"
        REFERRAL = "Referral"


class ConversationType(Enum):
    """
    Conversation type definitions.

    Attributes:
        DIRECT (int): One-to-one conversation (value=100).
        BROADCAST (int): One-to-many broadcast conversation (value=200).
    """

    DIRECT = 100
    BROADCAST = 200
