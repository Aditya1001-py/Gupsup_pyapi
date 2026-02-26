from datetime import datetime
from enum import Enum
from re import compile as re_compile
from hashlib import sha1 as hashlib_sha1
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Tuple,
    Type,
    Union,
    get_args,
    get_origin,
)
from bson import ObjectId
from typing_extensions import Annotated
from pydantic.alias_generators import to_camel, to_snake
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    AliasGenerator,
    Field,
    PlainSerializer,
    PrivateAttr,
    model_validator,
)
from logging import getLogger

from ..core.utils import parse_enum, validate_timestamp
from ..core.cache import CacheKey, ICacheStore, DEFAULT_CACHE_TIME
from ..core.base import TokenCodec, UniqueId
from .enums import SortingOrder

_LOGGER = getLogger(__name__)

UnixTimestamp = Annotated[
    datetime,
    AfterValidator(validate_timestamp),
    PlainSerializer(
        lambda v: v.isoformat().replace("+00:00", "Z"),
        return_type=str,
        when_used="json",
    ),
]


class BaseRequestModel(BaseModel):
    """
    Base class for all **request DTOs** (query parameters or request bodies).

    Provides a standardized configuration and preprocessing for incoming request data:

    Features:
      - Attribute population:
          Fields can be populated by their Python name even when an alias exists.
      - ORM compatibility:
          Instances can be created from ORM objects or classes with matching attributes.
      - Alias generation:
          * Input (validation): accepts camelCase field names (common in JSON payloads).
          * Output (serialization): emits snake_case field names (Python convention).
      - Enum preprocessing:
          * Supports direct Enum values, optional/union Enums, lists of Enums,
            and dicts with Enum keys or values.
          * Automatically parses raw request values into Enum members
            before Pydantic field validation.

    Why:
      Ensures consistent handling of request payloads across the application,
      so clients can send camelCase JSON while the backend works with
      Pythonic snake_case and real Enum members.

    ⚠️ Note:
      This base is **only for request types** (e.g., commands in POST bodies,
      queries in GET parameters). Response models should not inherit from this.
    """

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True,
        arbitrary_types_allowed=True,
        alias_generator=AliasGenerator(
            validation_alias=to_camel, serialization_alias=to_snake
        ),
    )

    @classmethod
    def _get_enum(cls, typ: Any) -> Optional[Type[Enum]]:
        if isinstance(typ, type) and issubclass(typ, Enum):
            return typ
        return None

    @classmethod
    def _resolve_enum_field(cls, typ: Any, value: Any) -> Any:
        origin = get_origin(typ)
        args = get_args(typ)

        # Direct Enum - supports integer values, string names, and enum instances
        if enum_cls := cls._get_enum(typ):
            return parse_enum(enum_cls, value)

        # Optional[T] or Union[T, None]
        if origin is Union:
            for arg in args:
                if arg is type(None):
                    continue
                try:
                    return cls._resolve_enum_field(arg, value)
                except Exception:
                    pass
            return value  # fallback

        # List[Enum]
        if origin in (list, List) and args:
            inner_type = args[0]
            if isinstance(value, list):
                return [cls._resolve_enum_field(inner_type, v) for v in value]

        # Dict[str, Enum] or Dict[Enum, V]
        if origin in (dict, Dict) and len(args) == 2 and isinstance(value, dict):
            key_type, val_type = args
            if cls._get_enum(val_type):
                return {
                    k: cls._resolve_enum_field(val_type, v) for k, v in value.items()
                }

            if cls._get_enum(key_type):
                return {
                    cls._resolve_enum_field(key_type, k): v for k, v in value.items()
                }

        return value  # unchanged

    @model_validator(mode="before")
    @classmethod
    def _prepare_enum_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        for field_name, model_field in cls.model_fields.items():
            field_camel_name = to_camel(field_name)
            raw_value = data.get(field_camel_name)
            if raw_value is None:
                continue

            data[field_camel_name] = cls._resolve_enum_field(
                model_field.annotation, raw_value
            )

        return data


class PaginatedModel(BaseModel):
    """
    Base class for pagination filters.

    Provides standard pagination fields: `page_index` and `page_size`,
    along with a computed property `skip` to support offset-based querying.

    Attributes:
      page_index (int): The current page number (1-based index). Default is 1.
      page_size (int): The number of items per page. Default is 20.
      skip (int, property): The number of items to skip (used in offset-based queries).
    """

    page_index: int = Field(
        default=1,
        ge=1,
        alias="pageIndex",
        description="The index of the page, starting from 1.",
    )
    page_size: int = Field(
        default=20, ge=1, alias="pageSize", description="The number of items per page."
    )

    @property
    def skip(self) -> int:
        """
        Compute the offset for database queries based on pagination.

        Formula:
          (page_index - 1) * page_size

        Returns:
          int: Number of items to skip.
        """
        return (self.page_index - 1) * self.page_size


class PaginatedTokenModel(BaseModel):
    """
    A reusable mixin model for stateless pagination using encrypted page tokens.

    This class is not meant to be used directly, but to be combined with
    application models such as `BaseQuery` or `BaseCommand`.

    Features:
      - Cursor-based / encrypted token pagination.
      - Stateless navigation (server does not need to store client state).
      - Token validation using a signature tied to the filter/query state.
      - Automatic page number tracking and navigation direction.

    Attributes:
      max_results (int): Maximum number of results to return per request.
      page_token (Optional[str]): Encrypted token representing the current page state.
    """

    _token: Any = PrivateAttr(None)  # Private attribute to store the decrypted token
    _token_sig: Optional[str] = PrivateAttr(None)
    _token_sig_key: str = PrivateAttr(default="_s")
    _token_dir: Optional[str] = PrivateAttr(None)
    _token_dir_key: str = PrivateAttr(default="_d")
    _token_page: int = PrivateAttr(default=1)
    _token_page_key: str = PrivateAttr(default="_p")

    max_results: int = Field(
        default=30, ge=1, alias="maxResults", description="Maximum results to return"
    )
    page_token: Optional[str] = Field(
        default=None,
        alias="pageToken",
        description="Pagination token for retrieving the next/previous set of results",
    )

    @property
    def _token_signature(self) -> str:
        """
        Compute and cache a signature for the filter state (excluding the token).

        The signature is embedded in generated tokens to ensure they cannot be
        reused across different filter states.

        Returns:
          str: SHA1 hex digest of the filter state signature.
        """

        if self._token_sig:
            return self._token_sig

        parts = [self.__class__.__name__]
        fields = self.model_dump(by_alias=False, exclude_none=True)
        fields.pop("page_token", None)
        parts.extend([str(x) for x in fields.values()])
        _LOGGER.debug("Token Signature Parts: %s", parts)

        concat = "".join(parts)
        self._token_sig = hashlib_sha1(concat.encode("utf-8")).hexdigest()
        return self._token_sig

    @property
    def token(self) -> Dict[str, Any]:
        """
        Decode and return structured token data.

        If `page_token` is provided, this method validates its signature, extracts
        pagination metadata (direction, page), and returns the remaining payload.

        Returns:
          Dict[str, Any]: Decoded token payload (excluding signature and paging metadata).
                          Returns an empty dict if no valid token is provided.
        """
        if self._token is not None:
            return self._token

        if not self.page_token:
            self._token = {}
            return self._token

        self._token = {}
        raw = TokenCodec().decode_token(self.page_token)

        signature = raw.pop(self._token_sig_key, None)
        if signature != self._token_signature:
            _LOGGER.warning("Token signature did not match.")
            return self._token

        self._token_dir = raw.pop(self._token_dir_key, None)
        if self._token_dir not in ("next", "prev"):
            _LOGGER.warning("Token direction invalid: %r", self._token_dir)
            return self._token

        page = int(raw.pop(self._token_page_key, 0) or 0)
        if self._token_dir == "next":
            page += 1
        elif self._token_dir == "prev":
            page = max(1, page - 1)

        self._token_page = page
        if self._token_page == 1:
            self._token_dir = "next"
            return self._token

        self._token = raw
        _LOGGER.debug(
            "RawToken: %s, Page:%d, Direction: %s", raw, page, self._token_dir
        )
        return self._token

    @property
    def direction(self) -> str:
        """
        Navigation direction extracted from the token.

        Returns:
          str: "next" or "prev". Defaults to "next" if no valid token is set.
        """
        if not self.page_token or not self._token_dir:
            return "next"
        return self._token_dir

    @property
    def page(self) -> int:
        """
        Current pagination page number.

        Computed from the decoded token and always >= 1.

        Returns:
          int: Page number (1-based index).
        """
        return self._token_page

    def generate_token(
        self,
        payload: Optional[Dict[str, Any]] = None,
        direction: str = "next",
    ) -> Optional[str]:
        """
        Generate a signed, encoded pagination token.

        The token embeds:
          - Cursor fields from `payload`.
          - Navigation direction ("next" or "prev").
          - Current page number.
          - A signature of the filter state.

        Args:
          payload (Optional[Dict[str, Any]]): Cursor fields (e.g., 'created', 'id').
          direction (str): Navigation direction ("next" or "prev").

        Returns:
          Optional[str]: Encoded token string if valid input is provided, otherwise None.

        Raises:
          ValueError: If `direction` is not "next" or "prev".
        """
        if not payload or not isinstance(payload, dict):
            return None

        if direction not in ("next", "prev"):
            raise ValueError("direction must be 'next' or 'prev'")

        _payload = {**payload}
        _payload[self._token_dir_key] = direction
        _payload[self._token_sig_key] = self._token_signature
        _payload[self._token_page_key] = self.page
        return TokenCodec().encode_token(_payload)

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class CacheableModel(BaseModel):
    """
    Filter model with caching options using dynamic cache key construction.

    This base class supports building flexible and uniquely identifiable cache keys using:
    - Static values
    - Runtime-evaluated resolvers (e.g. lambdas, properties)
    - Hash-compressed dynamic model field values

    Keys are constructed in a format-style (e.g., "User:{0}:{1}"), and dynamic values are
    mapped to placeholders at runtime using ICacheStore.
    """

    __cache_key__: str = __qualname__
    _PLACEHOLDER_REGEX = re_compile(r"(?<!{)\{(\d+)\}(?!})")

    _cache_key: CacheKey = PrivateAttr(default=CacheKey("Response", ["Response"]))
    _cache_key_fields: Optional[List[str]] = PrivateAttr(default=None)
    _cache_key_args: List[Any] = PrivateAttr(default_factory=list)
    _cache_key_lazy_args: List[Tuple[bool, Any]] = PrivateAttr(default_factory=list)

    def _load_cache_info(self) -> None:
        """
        Populate `_cache_key_fields` with names of all *public* model fields
        not marked as `cache_ignore=True` in their `json_schema_extra`.
        """

        key_fields = set()
        for cls in self.__class__.__mro__:
            model_fields = getattr(cls, "model_fields", None)
            if not model_fields:
                continue

            for name, field in model_fields.items():
                if name.startswith("_"):
                    continue

                extra = field.json_schema_extra or {}
                if extra.get("cache_ignore", False):
                    continue

                key_fields.add(name)
        self._cache_key_fields = list(key_fields)

    def _next_args_position(self, value: str) -> int:
        """
        Determine the next available positional index for a format string.

        Scans the input string for all numeric format placeholders like {0}, {1}, etc.,
        and returns the next unused index (i.e., one more than the highest existing index).

        Args:
            value (str): The format string to analyze.

        Returns:
            int: The next available positional index (starting from 0 if none exist).
        """
        matches = self._PLACEHOLDER_REGEX.findall(value)
        if not matches:
            return 0
        indices = {int(m) for m in matches}
        return max(indices) + 1

    bypass_cache: bool = Field(
        default=False,
        alias="bypassCache",
        description="When true, forces a fresh query by bypassing the cache.",
        json_schema_extra={"cache_ignore": True},
    )

    @property
    def cache_key(self) -> CacheKey:
        """
        Construct and return a cache key with an extra placeholder appended for
        hashed dynamic filter arguments.

        Ensures that:
            - Subclass-defined placeholders are preserved.
            - A new placeholder is added at the next available index.
            - The key itself is included as a prefix for later removal by prefix.

        Returns:
            CacheKey: A formatted cache key instance.
        """
        if self._cache_key_fields is None:
            self._load_cache_info()

        key = str(self._cache_key.key)
        self.add_cache_prefix(key)

        if self._cache_key_args or self._cache_key_fields:
            key += f"{{{self._next_args_position(key)}}}"

        return CacheKey(key, self._cache_key.prefixes.copy())

    @property
    def cache_ttl(self) -> int:
        """
        Get the time-to-live (TTL) value for the cache key.

        This represents the duration (in seconds) for which the response or data
        associated with this filter should be considered valid in the cache store.

        Returns:
            int: The configured TTL in seconds.
        """
        return self._cache_key.cache_time

    @cache_ttl.setter
    def cache_ttl(self, value: int) -> None:
        """
        Set the time-to-live (TTL) for the cache key.

        This allows dynamic adjustment of cache expiry duration based on runtime needs.

        Args:
            value (int): The new TTL value in seconds.
        """
        self._cache_key.cache_time = value

    def set_cache_key(
        self,
        key: str,
        ttl: int = DEFAULT_CACHE_TIME,
        prefixes: Optional[List[str]] = None,
    ) -> None:
        """
        Set a new cache key with optional time-to-live and custom prefixes.

        This method replaces the internal `_cache_key` with a new `CacheKey` instance,
        allowing you to define a fresh key string, optional prefixes for grouped invalidation,
        and a specific cache expiration time.

        Args:
            key (str): The base cache key string, which may contain format placeholders.
            ttl (int, optional): Time-to-live (in seconds) for the cache entry. Defaults to `DEFAULT_CACHE_TIME`.
            prefixes (Optional[List[str]]): List of prefix strings to be used for cache invalidation by group.
        """
        self._cache_key = CacheKey(key=key, prefixes=prefixes or [], cache_time=ttl)

    def add_cache_prefix(self, *prefixes: str) -> None:
        """
        Add one or more custom prefixes to the cache key.

        Args:
          *prefixes: Prefix strings to prepend in the cache key structure.
        """
        for prefix in prefixes:
            if prefix not in self._cache_key.prefixes:
                self._cache_key.prefixes.append(prefix)

    def add_cache_args(
        self,
        value: Optional[Any] = None,
        index: Optional[int] = None,
        resolver: Optional[Callable[[], Any]] = None,
        resolver_hased: bool = False,
    ) -> None:
        """
        Add a value to the cache key arguments — either a static value or a deferred resolver.

        This supports:
          - A static value via `value`
          - A callable (`resolver`) that returns a value at runtime
          - Control over whether the resolver's result should be hash-compressed (via `resolver_hased=True`)

        Args:
            value (Optional[Any]): A direct value to be added as a cache argument.
            index (Optional[int]): The index at which to insert the static value (if provided).
            resolver (Optional[Callable]): A deferred value provider (lambda or method).
            resolver_hased (bool): Whether to compress the result from the resolver into the hashable block.
        """
        if resolver:
            self._cache_key_lazy_args.append((resolver_hased, resolver))

        if value is not None:
            if index is None:
                self._cache_key_args.append(value)
            else:
                if index < 0 or index > len(self._cache_key_args):
                    raise IndexError(f"Index {index} out of bounds for cache args.")
                self._cache_key_args.insert(index, value)

    def build_cache_args(self) -> List[Any]:
        """
        Build the complete list of arguments to populate the cache key template.

        This combines:
          - Static values added via `add_cache_args(value=...)`
          - Lazy resolvers (via `add_cache_args(resolver=...)`), evaluated at runtime
              - If `resolver_hased=False`, the result is used directly
              - If `resolver_hased=True`, it is compressed into a hashed block
          - Remaining model fields (from `_cache_key_fields`) that:
              - Are not excluded by resolvers
              - Are not None

        The hashed block (final placeholder) includes:
          - All field values
          - All `resolver_hased=True` values

        Returns:
            List[Any]: A flat list of resolved arguments, where the final element is
                       a list of hashable values for compression.
        """
        if self._cache_key_fields is None:
            self._load_cache_info()

        lazy_values: List[Tuple[bool, Any]] = []
        for hased, resolver in self._cache_key_lazy_args:
            try:
                if callable(resolver) and (val := resolver()):
                    lazy_values.append((hased, val))
            except Exception as e:
                _LOGGER.warning("Error evaluating lazy cache arg: %s", e)

        cache_args = self._cache_key_args.copy() + [y for x, y in lazy_values if not x]
        hashed_block = [
            val
            for field in self._cache_key_fields or []
            if (val := getattr(self, field, None)) is not None
        ]
        hashed_block.extend([y for x, y in lazy_values if x])
        cache_args.append(hashed_block)

        return cache_args

    def prepare_cache_key(self, store: ICacheStore) -> CacheKey:
        """
        Generate a fully formatted cache key using the provided cache store.

        Substitutes all placeholders in the cache key template using positional arguments
        built from static values, resolvers, and dynamic fields.

        Args:
            store (ICacheStore): The cache store responsible for formatting the cache key.

        Returns:
            CacheKey: A cache key instance with resolved values and preserved prefixes.
        """

        cache_args = self.build_cache_args()
        cache_key = store.prepare_key(self.cache_key, *cache_args)
        _LOGGER.debug(
            "CacheKey: %s | CacheKey Prefixes: %s | CacheArgs: %s | CacheSelfKey: %s",
            cache_key.key,
            cache_key.prefixes,
            cache_args,
            self.cache_key,
        )
        return cache_key

    def prepare_cache_key_prefix(self, store: ICacheStore) -> List[str]:
        """
        Generate fully formatted cache key prefixes using dynamic arguments.

        Substitutes positional arguments into each stored cache key prefix using the
        provided cache store.

        Useful for performing bulk or group cache invalidation by key prefix.

        Args:
            store (ICacheStore): The cache store responsible for formatting cache key prefixes.

        Returns:
            List[str]: A list of fully formatted cache key prefixes.
        """
        cache_args = self.build_cache_args()
        prefixes = [
            store.prepare_key_prefix(x, *cache_args) for x in self.cache_key.prefixes
        ]
        return prefixes

    async def remove_on_bypass_async(self, store: ICacheStore) -> None:
        """
        Remove all cached entries associated with this filter's key prefixes.

        This is typically used when bypassing the cache is required, or to ensure
        that outdated entries are cleared from Redis or any other backing cache store.

        Args:
            store (ICacheStore): The cache store instance used to perform the deletion.
        """
        if not self.bypass_cache:
            return

        prefixes = self.prepare_cache_key_prefix(store)
        await store.remove_by_prefixes_async(prefixes)

    def model_post_init(self, __context: Any) -> None:
        super().model_post_init(__context)

        # Auto-register a class-based cache key if set
        if key := getattr(self, "__cache_key__", None):
            self.set_cache_key(key=key, prefixes=[key])

        _LOGGER.debug("[CacheableModel] __cache_key__: %s", self.__cache_key__)


class SortingModel(BaseModel):
    """
    Represents sorting configuration for queries.

    Attributes:
      column_type (str):
        The column on which sorting is applied.
        Example: "date", "title", "views".
        Alias in external JSON: `columnType`.

      sort_order (SortingOrder):
        Sorting order. Defaults to `DESCENDING`, meaning latest or higher values appear first.
        Allowed values: `ASCENDING`, `DESCENDING`.
        Alias in external JSON: `sortOrder`.
    """

    column_type: str = Field(
        ..., description="The column on which sorting is applied.", alias="columnType"
    )
    sort_order: SortingOrder = Field(
        default=SortingOrder.DESCENDING,
        description="Sorting order. Defaults to DESCENDING (latest items first).",
        alias="sortOrder",
    )


class ByIdModel(BaseModel):
    """
    Base model for entities or queries identified by a unique `_id`.

    Features:
      - Validates that the ID is a 24-character string (commonly a MongoDB ObjectId).
      - Provides an `id` property for safe, validated get/set access.
    """

    _id: Optional[Union[str, UniqueId]] = PrivateAttr(None)

    @property
    def id(self) -> Union[str, UniqueId]:
        """
        Get the entity ID.

        Returns:
          str: The validated 24-character entity ID.

        Raises:
          ValueError: If the ID has not been set or is empty.
        """
        if not self._id:
            raise ValueError("Entity ID can't be null or empty.")
        return self._id

    @id.setter
    def id(self, id: Union[str, UniqueId]) -> None:
        """
        Set the entity ID with validation.

        Args:
          id (str): A string representing a 24-character entity ID.

        Raises:
          ValueError: If the ID is not a string or not exactly 24 characters.
        """
        if not id:
            raise ValueError("ID cannot be null or empty.")

        if not isinstance(id, (str, UniqueId, ObjectId)):
            raise ValueError("ID must be a string or UniqueId.")

        if isinstance(id, str) and len(id) != 24:
            raise ValueError("ID must be exactly 24 characters.")

        self._id = id


class ByIdCacheableModel(CacheableModel, ByIdModel):
    """
    Cache-enabled query model for fetching entities by `_id`.

    Extends `ByIdModel` with:
      - Automatic cache key registration during initialization.
      - Cache key patterns embedding the entity ID (e.g., `SomeQuery:{id}`).
    """

    def model_post_init(self, __context: Any) -> None:
        super().model_post_init(__context)
        if "{0}" not in self.__cache_key__:
            key = f"{self.__cache_key__}:{{0}}"
            self.set_cache_key(key=key, prefixes=[key])

        self.add_cache_args(resolver=lambda: self.id)


class ByLanguageIdModel(BaseModel):
    """
    Base model for filtering resources by language identifier.

    Features:
        - Validates that `language_id` is a 24-character string (e.g., MongoDB ObjectId).
        - Provides safe property access for reading and updating the language ID.
        - Includes a helper method (`has_valid_language_id`) to check validity.
    """

    _language_id: Optional[str] = PrivateAttr(default=None)

    @property
    def language_id(self) -> str:
        """
        Get the validated language ID.

        Returns:
          str: The 24-character language ID.

        Raises:
          ValueError: If the ID has not been set or is invalid.
        """
        if not self._language_id:
            raise ValueError("Language ID cannot be null or empty.")
        return self._language_id

    @language_id.setter
    def language_id(self, language_id: str) -> None:
        """
        Set the language ID with validation.

        Args:
          language_id (str): A 24-character string ID.

        Raises:
          ValueError: If the ID is not a string or not exactly 24 characters.
        """
        if not isinstance(language_id, str):
            raise ValueError("Language ID must be a string.")
        if len(language_id) != 24:
            raise ValueError("Language ID must be exactly 24 characters.")
        self._language_id = language_id

    def has_valid_language_id(self) -> bool:
        """
        Check if the model has a valid language ID.

        Returns:
          bool: True if a valid ID is set, otherwise False.
        """
        return self._language_id is not None

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByLanguageIdCacheableModel(ByLanguageIdModel, CacheableModel):
    """
    Cache-aware model for filtering resources by language identifier.

    Extends:
      - All validation and accessor functionality from `ByLanguageIdModel`.

    Additional Features:
      - Automatically registers the `language_id` as part of the cache key arguments.
      - Ensures cache lookups are tied to the specific language context
        (e.g., `ResourceQuery:{language_id}`).
    """

    def model_post_init(self, __context: Any) -> None:
        super().model_post_init(__context)
        self.add_cache_args(
            resolver=lambda: self.language_id if self.has_valid_language_id() else None,
            resolver_hased=True,
        )


class CampaignTrackingModel(BaseModel):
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
