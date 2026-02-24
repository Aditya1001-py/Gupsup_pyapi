from datetime import datetime, timezone
from typing import Optional
from pydantic import Field
from .base import SoftDeletedEntity
from ...core.base import UniqueId


class LocalizedProperty(SoftDeletedEntity):
    __collection__ = "localizedproperties"
    
    entity_id: UniqueId = Field(
        ..., description="Reference ID of the entity this localization belongs to."
    )
    language_id: str = Field(..., description="Language identifier (e.g., 'en', 'hi').")
    locale_key_group: Optional[str] = Field(
        default=None,
        description="Optional grouping key for categorizing localized keys.",
    )
    locale_key: str = Field(..., description="Unique key for the localized string.")
    locale_value: str = Field(..., description="Translated value for the locale key.")

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the localization was added.",
    )
    created_by: str = Field(
        ..., description="User ID of the person who added the localization."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Last modification timestamp."
    )
    modified_by: Optional[UniqueId] = Field(
        default=None,
        description="User ID of the person who last modified the localization.",
    )
    is_active: bool = Field(
        default=True,
        description="Indicates if this localized entry is currently active.",
    )

    class Fields(SoftDeletedEntity.Fields):
        ENTITY_ID = "EntityId"
        LANGUAGE_ID = "LanguageId"
        LOCALE_KEY_GROUP = "LocaleKeyGroup"
        LOCALE_KEY = "LocaleKey"
        LOCALE_VALUE = "LocaleValue"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"
