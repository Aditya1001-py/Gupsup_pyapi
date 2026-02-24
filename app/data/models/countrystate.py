from enum import Enum
from typing import List, Optional
from pydantic import Field
from datetime import datetime, timezone

from .base import SoftDeletedEntity, BaseEntity
from ...core.base import UniqueId


class CountryStateType(Enum):
    """Enum representing the type of state."""

    STATE = 100
    UNION_TERRITORY = 101


class CountryState(SoftDeletedEntity):
    """Model representing a state or union territory in a country."""

    __collection__ = "countrystates"

    type_id: int = Field(
        default=CountryStateType.STATE.value,
        description="Type of state: State or Union Territory.",
    )
    country_id: UniqueId = Field(..., description="ID of the parent country.")
    name: str = Field(..., description="Name of the state or union territory.")
    iso_code: str = Field(..., description="ISO code of the state or union territory.")
    capital_name: Optional[str] = Field(
        default=None,
        description="Name of the capital city of the state or union territory.",
    )
    capital_district_id: Optional[UniqueId] = Field(
        default=None, description="ID of the capital district."
    )
    latitude: Optional[float] = Field(
        default=None, description="Latitude of the state's center or capital."
    )
    longitude: Optional[float] = Field(
        default=None, description="Longitude of the state's center or capital."
    )
    description: Optional[str] = Field(
        default=None, description="Additional details about the state."
    )
    district_count: int = Field(
        default=0, description="Number of districts in the state or union territory."
    )
    postal_code_count: int = Field(
        default=0, description="Number of postal codes in the state or union territory."
    )
    is_main: bool = Field(
        default=True, description="Indicates if the state is main state."
    )
    pcp_category_ids: Optional[List[str]] = Field(
        default=None, description="List of PCP (Panchayat Chunav Poster) category IDs associated with the state."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this state."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the state entry was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this entry."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the state entry was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified this entry."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the state is currently active."
    )

    @property
    def state_type(self) -> CountryStateType:
        return CountryStateType(self.type_id)

    @state_type.setter
    def state_type(self, _type: CountryStateType):
        self.type_id = _type.value

    class Fields(SoftDeletedEntity.Fields):
        """Field names for use in database queries or references."""

        TYPE_ID = "TypeId"
        COUNTRY_ID = "CountryId"
        NAME = "Name"
        ISO_CODE = "IsoCode"
        CAPITAL_NAME = "CapitalName"
        CAPITAL_DISTRICT_ID = "CapitalDistrictId"
        LATITUDE = "Latitude"
        LONGITUDE = "Longitude"
        DESCRIPTION = "Description"
        DISTRICT_COUNT = "DistrictCount"
        POSTAL_CODE_COUNT = "PostalCodeCount"
        IS_MAIN = "IsMain"
        PCP_CATEGORY_IDS = "PcpCategoryIds"
        SORTING_ORDER = "SortingOrder"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class CountryDistrict(SoftDeletedEntity):
    """Model representing a country district with geographical and administrative details."""

    __collection__ = "countrydistricts"

    country_id: UniqueId = Field(..., description="ID of the parent country.")
    state_id: UniqueId = Field(
        ..., description="ID of the state to which this district belongs."
    )
    name: str = Field(..., description="Name of the district.")
    latitude: Optional[float] = Field(
        default=None, description="Latitude of the district center."
    )
    longitude: Optional[float] = Field(
        default=None, description="Longitude of the district center."
    )
    description: Optional[str] = Field(
        default=None, description="Additional description for the district."
    )
    postal_code_count: int = Field(
        default=0, description="Number of postal codes within the district."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this district."
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Timestamp when the district entry was created.",
    )
    created_by: str = Field(
        ..., description="Identifier of the user who created this entry."
    )
    modified_at: Optional[datetime] = Field(
        default=None, description="Timestamp when the district entry was last modified."
    )
    modified_by: Optional[str] = Field(
        default=None, description="Identifier of the user who last modified this entry."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the district is currently active."
    )

    class Fields(SoftDeletedEntity.Fields):
        """Field names for use in database queries or references."""

        COUNTRY_ID = "CountryId"
        STATE_ID = "StateId"
        NAME = "Name"
        LATITUDE = "Latitude"
        LONGITUDE = "Longitude"
        DESCRIPTION = "Description"
        POSTAL_CODE_COUNT = "PostalCodeCount"
        SORTING_ORDER = "SortingOrder"
        CREATED_AT = "CreatedAt"
        CREATED_BY = "CreatedBy"
        MODIFIED_AT = "ModifiedAt"
        MODIFIED_BY = "ModifiedBy"
        IS_ACTIVE = "IsActive"


class CountryStateParty(BaseEntity):
    """Model representing the association between a state and a political party."""

    __collection__ = "countrystateparties"

    state_id: UniqueId = Field(..., description="ID of the associated state.")
    party_id: UniqueId = Field(..., description="ID of the associated political party.")
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this association."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the association is currently active."
    )

    class Fields(BaseEntity.Fields):
        """Field constants for database operations or references."""

        STATE_ID = "StateId"
        PARTY_ID = "PartyId"
        SORTING_ORDER = "SortingOrder"
        IS_ACTIVE = "IsActive"
