from enum import Enum
from typing import Optional
from pydantic import Field

from ...core.base import UniqueId
from .base import SoftDeletedEntity, AuditableEntity


class CountryStateType(Enum):
    """Enum representing the type of state."""

    STATE = 100
    UNION_TERRITORY = 101


class Country(SoftDeletedEntity, AuditableEntity):
    """Model representing a country."""

    __collection__ = "countries"

    name: str = Field(..., description="Name of the country.")
    iso_code: str = Field(
        ..., description="ISO 2-letter country code (e.g., 'IN', 'US')."
    )
    iso3_code: str = Field(
        ..., description="ISO 3-letter country code (e.g., 'IND', 'USA')."
    )
    capital_name: Optional[str] = Field(
        default=None, description="Name of the capital city."
    )
    capital_state_id: Optional[UniqueId] = Field(
        default=None, description="ID of the state where the capital is located."
    )
    currency_code: Optional[str] = Field(
        default=None, description="Currency code (e.g., 'INR', 'USD')."
    )
    currency_symbol: Optional[str] = Field(
        default=None, description="Currency symbol (e.g., '₹', '$')."
    )
    latitude: Optional[float] = Field(
        default=None, description="Latitude of the country center."
    )
    longitude: Optional[float] = Field(
        default=None, description="Longitude of the country center."
    )
    dialcode: Optional[str] = Field(
        default=None, description="International dialing code (e.g., '+91', '+1')."
    )
    phone_regex: Optional[str] = Field(
        default=None, description="Regex pattern for validating phone numbers."
    )
    description: Optional[str] = Field(
        default=None, description="Additional description for the country."
    )
    state_count: int = Field(default=0, description="Number of states in the country.")
    district_count: int = Field(
        default=0, description="Number of districts in the country."
    )
    postal_code_count: int = Field(
        default=0, description="Number of postal codes in the country."
    )
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this country."
    )
    flag_svg_url: Optional[str] = Field(
        default=None, description="URL to the country's flag SVG image."
    )
    is_active: bool = Field(
        default=True, description="Indicates if the country is currently active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Country model."""

        NAME = "Name"
        ISO_CODE = "IsoCode"
        ISO3_CODE = "Iso3Code"
        CAPITAL_NAME = "CapitalName"
        CAPITAL_STATE_ID = "CapitalStateId"
        CURRENCY_CODE = "CurrencyCode"
        CURRENCY_SYMBOL = "CurrencySymbol"
        LATITUDE = "Latitude"
        LONGITUDE = "Longitude"
        DIALCODE = "Dialcode"
        PHONE_REGEX = "PhoneRegex"
        DESCRIPTION = "Description"
        STATE_COUNT = "StateCount"
        DISTRICT_COUNT = "DistrictCount"
        POSTAL_CODE_COUNT = "PostalCodeCount"
        SORTING_ORDER = "SortingOrder"
        FLAG_SVG_URL = "FlagSvgUrl"
        IS_ACTIVE = "IsActive"


class CountryState(SoftDeletedEntity, AuditableEntity):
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
    sorting_order: int = Field(
        default=0, description="Defines the sorting order for this state."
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

    class F(SoftDeletedEntity.F, AuditableEntity.F):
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
        SORTING_ORDER = "SortingOrder"
        IS_ACTIVE = "IsActive"


class CountryDistrict(SoftDeletedEntity, AuditableEntity):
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
    is_active: bool = Field(
        default=True, description="Indicates if the district is currently active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Field names for use in database queries or references."""

        COUNTRY_ID = "CountryId"
        STATE_ID = "StateId"
        NAME = "Name"
        LATITUDE = "Latitude"
        LONGITUDE = "Longitude"
        DESCRIPTION = "Description"
        POSTAL_CODE_COUNT = "PostalCodeCount"
        SORTING_ORDER = "SortingOrder"
        IS_ACTIVE = "IsActive"
