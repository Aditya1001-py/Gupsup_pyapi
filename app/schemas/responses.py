from enum import Enum
from datetime import datetime, timezone
from typing import (
    Any,
    Dict,
    List,
    Optional,
    Type,
    Generic,
    TypeVar,
    Union,
    cast,
)
from random import shuffle as list_shuffle
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, AliasGenerator, Field
from pydantic.alias_generators import to_camel, to_snake
from ..core.utils import T
from ..core.base import TokenCodec


def _datetime_converter(dt: Optional[datetime]) -> Optional[Union[int, str]]:
    """Converts a datetime to a Unix timestamp in IST (UTC+5:30)."""

    if dt is None:
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.isoformat()


def _enum_converter(en: Optional[Enum]) -> Optional[str]:
    """Converts an Enum value to its name, or returns None if input is None."""

    if en is None:
        return None
    elif isinstance(en, Enum):
        return en.name.upper()
    return en


def _remove_none_values(data: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively remove None values from a dictionary or list."""

    if isinstance(data, dict):
        return {k: _remove_none_values(v) for k, v in data.items() if v is not None}
    elif isinstance(data, list):
        return [_remove_none_values(item) for item in data if item is not None]
    else:
        return data


class ApiJSONResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
        content = _remove_none_values(content)
        return super().render(content)


class BaseResponse(BaseModel):
    """Base response model with alias and serialization configuration.

    Automatically converts field names:
    - From snake_case (input/validation) to camelCase (JSON output)
    - Applies custom JSON encoders for datetime and Enum types
    """

    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=AliasGenerator(
            validation_alias=to_snake, serialization_alias=to_camel
        ),
        json_encoders={datetime: _datetime_converter, Enum: _enum_converter},
    )


class MessageResponse(BaseResponse):
    """A simple response model containing a list of messages."""

    messages: List[str] = Field(default_factory=list, description="Response messages.")


class ErrorResponseDetail(BaseResponse):
    """Detailed information about where an API error occurred.

    Includes the HTTP method and request URL for easier debugging and logging.
    """

    method: str = Field(
        ..., description="The HTTP method used in the API request (e.g., GET, POST)."
    )
    url: str = Field(
        ..., description="The URL of the request where the validation error occurred."
    )


class ErrorResponse(BaseResponse):
    """Standardized error response returned by the API.

    Includes the HTTP status code, error message, source, and optional request context.
    """

    code: int = Field(..., description="The HTTP status code representing the error.")
    description: str = Field(
        ..., description="A brief message describing the nature of the error."
    )
    source: str = Field(
        ..., description="The source of the error (e.g., service or module name)."
    )
    details: Optional[ErrorResponseDetail] = Field(
        None, description="Additional context about where the error occurred."
    )


class ValidationErrorItem(BaseResponse):
    """Details about a specific field validation error.

    Includes the field name, its location in the request, and a descriptive message.
    """

    field: str = Field(..., description="The name of the field that is not valid.")
    location: List[str] = Field(
        default_factory=list,
        description="The location of the field in the request (e.g., body, query).",
    )
    message: str = Field(
        ..., description="A message describing why the field is invalid."
    )


class ValidationErrorDetails(ErrorResponseDetail):
    """Detailed information about validation errors in an API request.

    Extends error details with a list of field-level validation issues.
    """

    errors: List[ValidationErrorItem] = Field(
        default_factory=list, description="A list of specific validation errors."
    )


class ValidationErrorResponse(ErrorResponse):
    """Standard response model for validation errors.

    Overrides the details field to include structured validation error details.
    """

    details: ValidationErrorDetails = Field(  # type: ignore
        default_factory=ValidationErrorDetails,  # type: ignore
        description="Structured details about the validation errors encountered.",
    )


class PaginatedPageInfo(BaseResponse):
    """Pagination metadata for index-based pagination.

    Includes total item count, current page index, page size,
    and flags for next/previous page availability.
    """

    total_count: int = Field(
        0, description="The total number of items across all pages."
    )
    page_index: int = Field(1, description="The current page index (starting from 1).")
    page_size: int = Field(20, description="The number of items per page.")
    total_pages: int = Field(
        default=0, description="The total number of pages available."
    )
    has_next_page: bool = Field(
        False, description="Indicates if there is a next page available."
    )
    has_previous_page: bool = Field(
        False, description="Indicates if there is a previous page available."
    )


class PaginatedTokenPageInfo(BaseResponse):
    """Pagination metadata for token-based pagination.

    Includes optional tokens for navigating to the next and previous pages.
    """

    next_page_token: Optional[str] = Field(
        default=None, description="The token for the next page."
    )
    previous_page_token: Optional[str] = Field(
        default=None, description="The token for the previous page."
    )

    @staticmethod
    def generate_token(value: Dict[str, Any]) -> Optional[str]:
        """Generate an encrypted token from the given object."""
        if value is None:
            return None

        return TokenCodec().encode_token(value)


TPageInfo = TypeVar("TPageInfo", PaginatedPageInfo, PaginatedTokenPageInfo)


class PaginatedResponse(BaseResponse, Generic[T]):
    """A generic paginated response containing pagination info and a list of items."""

    page_info: Union[PaginatedPageInfo, PaginatedTokenPageInfo] = Field(
        ..., description="Information about the pagination."
    )
    items: List[T] = Field(
        default_factory=list, description="The list of items on the current page."
    )

    @staticmethod
    def empty(
        info_type: Type[Union[PaginatedPageInfo, PaginatedTokenPageInfo]], **kwargs
    ) -> "PaginatedResponse":
        """Creates an empty paginated response with the given page info type."""
        page_info = info_type(**kwargs)
        return PaginatedResponse.model_validate({"page_info": page_info, "items": []})

    @staticmethod
    def success(
        items: List[T],
        info_type: Type[Union[PaginatedPageInfo, PaginatedTokenPageInfo]],
        **kwargs
    ) -> "PaginatedResponse":
        """Creates a paginated response with items and pagination info."""
        page_info = info_type(**kwargs)
        return PaginatedResponse(page_info=page_info, items=items)

    def shuffle(self) -> None:
        """Randomly shuffles the items in the paginated response."""
        list_shuffle(self.items)


class PaginatedTokenResponse(BaseResponse, Generic[T]):
    """A generic paginated response containing pagination info and a list of items."""

    page_info: PaginatedTokenPageInfo = Field(
        ..., description="Information about the pagination."
    )
    items: List[T] = Field(
        default_factory=list, description="The list of items on the current page."
    )

    @staticmethod
    def empty() -> "PaginatedTokenResponse":
        """Creates an empty paginated response with the given page info type."""
        return PaginatedTokenResponse(
            page_info=PaginatedTokenPageInfo(),
            items=[],
        )

    @staticmethod
    def success(
        items: List[T], page_info: PaginatedTokenPageInfo
    ) -> "PaginatedResponse":
        """Creates a paginated response with items and pagination info."""

        return PaginatedTokenResponse(page_info=page_info, items=items)

    def shuffle(self) -> None:
        """Randomly shuffles the items in the paginated response."""
        list_shuffle(self.items)


class MediaTypes:
    JSON = "application/json"
    HTML = "text/html"
    PLAIN = "text/plain"
    PDF = "application/pdf"


class ApiErrorResponses:
    BAD_REQUEST = {"model": ErrorResponse, "description": "Bad Request"}  # 400
    UNAUTHORIZED = {"model": ErrorResponse, "description": "Unauthorized"}  # 401
    FORBIDDEN = {"model": ErrorResponse, "description": "Forbidden"}  # 403
    NOT_FOUND = {"model": ErrorResponse, "description": "Resource Not Found"}  # 404
    CONFLICT = {"model": ErrorResponse, "description": "Conflict"}  # 409
    TOO_MANY_REQUESTS = {
        "model": ErrorResponse,
        "description": "Too Many Requests",
    }  # 429
    LOCKED = {"model": ErrorResponse, "description": "Resource Locked"}  # 423
    VALIDATION_ERROR = {
        "model": ValidationErrorResponse,
        "description": "Validation Error",  # 422
    }
    INTERNAL_SERVER_ERROR = {
        "model": ErrorResponse,
        "description": "Internal Server Error",  # 500
    }
    SERVICE_UNAVAILABLE = {
        "model": ErrorResponse,
        "description": "Service Unavailable",  # 503
    }
    GATEWAY_TIMEOUT = {
        "model": ErrorResponse,
        "description": "Gateway Timeout",  # 504
    }


class CountryPhoneModel(BaseResponse):
    """Model representing a phone country."""

    id: str = Field(..., description="Unique identifier for the country.")
    name: str = Field(..., description="Name of the country.")
    iso_code: str = Field(..., description="ISO code for the country (e.g., 'US').")
    dialcode: str = Field(..., description="Dial code for the country (e.g., '+1').")
    flag_url: Optional[str] = Field(
        default=None, description="URL of the country's flag image."
    )

    @classmethod
    def default(cls) -> "CountryPhoneModel":
        return cls(
            id="64d6c9118312cbbe140a8daf",
            name="India",
            iso_code="IN",
            dialcode="+91",
            flag_url="https://drawfixpub.b-cdn.net/images/in.png",
        )
