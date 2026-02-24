from os import makedirs
from pathlib import Path
from diskcache import Cache
from re import sub as re_sub
from asyncio import to_thread
from functools import lru_cache
from importlib import import_module
from abc import ABC, abstractmethod
from hashlib import new as new_hashlib
from dataclasses import dataclass, field
from pydantic import BaseModel
from redis import Redis as SyncRedis
from redis.asyncio import Redis as AsyncRedis
from typing import Any, Callable, Iterable, List, Optional, Union, cast
from pickle import dumps as pickle_dumps, loads as pickle_loads, HIGHEST_PROTOCOL
from msgpack import packb as msgpack_packb
from ..core.config import CacheConfig, get_cache_config
from .logging import get_logger

_LOGGER = get_logger(__name__)
DEFAULT_CACHE_TIME = get_cache_config().default_ttl
ADMIN_PREFIX = "admin:"


@dataclass
class CacheKey:
    """
    Represents a cache key with optional prefixes and a TTL (time-to-live) value.
    Supports flexible formatting via arguments and keyword arguments.

    Attributes:
      key (str): The base cache key, potentially containing placeholders for formatting.
      prefixes (List[str]): Optional prefixes to be used for grouping or clearing keys.
      cache_time (int): Time-to-live (in seconds) for the cache entry.
    """

    key: str
    prefixes: List[str] = field(default_factory=list)
    cache_time: int = DEFAULT_CACHE_TIME

    def _where_not_null(self) -> List[str]:
        """Filter out None values from prefixes."""
        return [x for x in self.prefixes if x is not None]

    def __post_init__(self):
        """Ensure cache_time is set and prefixes are cleaned of None values."""
        self.prefixes = self._where_not_null()
        if not self.cache_time:
            self.cache_time = DEFAULT_CACHE_TIME

    def create(
        self, formatter: Callable[[Any], Any], *args: Any, **kwargs: Any
    ) -> "CacheKey":
        """
        Generate a formatted copy of the cache key and prefixes using provided arguments.

        Args:
          formatter (Callable): Function used to transform each argument into a string-safe format.
          *args (Any): Positional values to be used for formatting.
          **kwargs (Any): Named values to be used for formatting with placeholders.

        Returns:
          CacheKey: A new instance of CacheKey with formatted key and prefixes.
        """

        formatted_args = [formatter(arg) for arg in args]
        formatted_kwargs = {k: formatter(v) for k, v in kwargs.items()}
        new_key = self._safe_format(self.key, *formatted_args, **formatted_kwargs)

        new_prefixes = [
            self._safe_format(p, *formatted_args, **formatted_kwargs)
            for p in self.prefixes
        ]

        return CacheKey(new_key, new_prefixes, self.cache_time)

    def clean(self) -> "CacheKey":
        """
        Remove unresolved `{}` placeholders from key and prefixes to avoid caching issues.

        Returns:
        CacheKey: A cleaned version of the current CacheKey with placeholders stripped.
        """
        return CacheKey(
            key=self._strip(self.key),
            prefixes=[self._strip(p) for p in self.prefixes],
            cache_time=self.cache_time,
        )

    @staticmethod
    def _safe_format(template: str, *args: Any, **kwargs: Any) -> str:
        """
        Attempt to format a string with provided arguments. Returns original if format fails.

        Args:
          template (str): The template string.
          *args (Any): Positional formatting arguments.
          **kwargs (Any): Keyword formatting arguments.

        Returns:
          str: Formatted string or original template if error occurs.
        """
        try:
            return template.format(*args, **kwargs)
        except (KeyError, IndexError):
            return template

    @staticmethod
    def _strip(template: str) -> str:
        """
        Strip unresolved placeholders from the template string.

        Args:
          template (str): A string that may contain `{...}` placeholders.

        Returns:
          str: The string with placeholders removed.
        """
        return re_sub(r"\{[^}]+}", "", template)

    def __eq__(self, other: Any) -> bool:
        """Compare cache keys based on case-insensitive key string."""
        if not isinstance(other, CacheKey):
            return False
        return self.key.lower() == other.key.lower()

    def __hash__(self) -> int:
        """Hash the cache key using case-insensitive key."""
        return hash(self.key.lower())


class ICacheKeyService(ABC):
    """
    Interface for a cache key service responsible for formatting and generating
    cache keys with support for TTL and dynamic parameter substitution.
    """

    @abstractmethod
    def prepare_key(self, cache_key: CacheKey, *args: Any, **kwargs: Any) -> CacheKey:
        """
        Create a formatted cache key using provided positional and named arguments.

        Args:
          cache_key (CacheKey): The cache key template to format.
          *args (Any): Positional arguments for formatting.
          **kwargs (Any): Keyword arguments for formatting.

        Returns:
          CacheKey: A new CacheKey object with formatted key and prefixes.
        """
        pass

    @abstractmethod
    def prepare_key_with_default_cache(
        self, cache_key: CacheKey, *args: Any, **kwargs: Any
    ) -> CacheKey:
        """
        Create a formatted cache key and apply the default cache TTL.

        Args:
          cache_key (CacheKey): The base cache key to be formatted.
          *args (Any): Positional formatting arguments.
          **kwargs (Any): Named formatting arguments.

        Returns:
          CacheKey: A formatted CacheKey with default TTL set.
        """
        pass

    @abstractmethod
    def prepare_key_prefix(self, prefix: str, *args: Any, **kwargs: Any) -> str:
        """
        Format a string prefix with positional and named parameters,
        normalized for cache key safety.

        Args:
          prefix (str): The key prefix template with placeholders.
          *args (Any): Positional parameters for formatting.
          **kwargs (Any): Named parameters for formatting.

        Returns:
          str: The fully formatted key prefix.
        """
        pass


class CacheKeyService(ICacheKeyService):
    """
    Service class responsible for preparing and formatting cache keys consistently.
    Supports dynamic generation using positional and named parameters and custom TTL handling.
    """

    def __init__(self, settings: CacheConfig):
        """
        Initialize the CacheKeyService.

        Args:
          settings (CacheSettings): Configuration containing default TTL and other options.
        """
        self._settings = settings

    @property
    def hash_algorithm(self) -> str:
        """Hash algorithm to use for hashing ID collections."""
        return "sha1"

    def _create_ids_hash(self, ids: Iterable[Union[int, str]]) -> str:
        """
        Create a consistent hash string from a list of identifiers.

        Args:
          ids (Iterable[Union[int, str]]): A list of strings or integers.

        Returns:
          str: A SHA1 hash representing the joined and sorted IDs.
        """
        sorted_ids = sorted(str(i) for i in ids if i is not None)
        joined = ",".join(sorted_ids)
        return new_hashlib(self.hash_algorithm, joined.encode("utf-8")).hexdigest()

    def _is_base_entity(self, obj: Any) -> bool:
        """
        Determine if the object is an instance of a BaseEntity subclass,
        using the presence of '__collection__' as an implicit marker.
        """
        return hasattr(obj.__class__, "__collection__")

    def _create_cache_key_parameter(self, param: Any) -> Any:
        """
        Normalise *param* into a stable, string‑safe value for inclusion in a cache key.

        Rules
        -----
        * ``None``                     → ``"null"``
        * Iterable[int|str]            → SHA-1 hash of sorted IDs
        * Iterable[BaseEntity]         → hash of sorted, non-null entity IDs
        * BaseEntity                   → the entity's ``id`` as string
        * ``float``                    → fixed-point decimal string
        * Fallback (any other object)  → MsgPack-serialise, then SHA-1 of bytes

        Any serialisation/hashing error drops back to ``str(param)``.
        """
        if param is None:
            return "null"

        if isinstance(param, (list, tuple)):
            if all(isinstance(i, (int, str)) for i in param):
                return self._create_ids_hash(param)
            if all(self._is_base_entity(i) for i in param):
                return self._create_ids_hash([str(getattr(i, "id")) for i in param])

        if self._is_base_entity(param):
            return str(getattr(param, "id"))

        if isinstance(param, float):
            return format(param, "f")

        if isinstance(param, (int, str, bool)):
            return str(param)

        try:
            packed = cast(bytes, msgpack_packb(param, use_bin_type=True))
            return new_hashlib(self.hash_algorithm, packed).hexdigest()
        except Exception:
            return str(param)

    def prepare_key(self, cache_key: CacheKey, *args: Any, **kwargs: Any) -> CacheKey:
        return cache_key.create(self._create_cache_key_parameter, *args, **kwargs)

    def prepare_key_with_default_cache(
        self, cache_key: CacheKey, *args: Any, **kwargs: Any
    ) -> CacheKey:
        new_key = self.prepare_key(cache_key, *args, **kwargs)
        new_key.cache_time = self._settings.default_ttl
        return new_key

    def prepare_key_prefix(self, prefix: str, *args: Any, **kwargs: Any) -> str:
        try:
            formatted_args = [self._create_cache_key_parameter(arg) for arg in args]
            formatted_kwargs = {
                k: self._create_cache_key_parameter(v) for k, v in kwargs.items()
            }
            return prefix.format(*formatted_args, **formatted_kwargs)
        except (IndexError, KeyError):
            return prefix  # fallback if formatting fails


class ICacheStore(ICacheKeyService):
    """
    Interface for a generic cache store that supports both synchronous and asynchronous methods
    for storing, retrieving, and removing cache entries.
    """

    @abstractmethod
    def set(self, key: CacheKey, value: Any):
        """
        Store a value in the cache for the given key.

        :param key: A CacheKey object containing the key string and metadata.
        :param value: The value to be stored (can be any serializable Python object).
        """
        raise NotImplementedError()

    @abstractmethod
    def get(self, key: CacheKey) -> Optional[Any]:
        """
        Retrieve a cached value using the specified key.

        :param key: A CacheKey object.
        :return: The cached value, or None if not found or expired.
        """
        raise NotImplementedError()

    @abstractmethod
    def remove(self, key: CacheKey):
        """
        Remove a specific item from the cache.

        :param key: A CacheKey object identifying the item to remove.
        """
        raise NotImplementedError()

    @abstractmethod
    def remove_by_prefixes(self, prefixes: List[str]):
        """
        Remove all cache entries that match the given list of key prefixes.

        :param prefixes: List of key prefixes to match against.
        """
        raise NotImplementedError()

    @abstractmethod
    def remove_all(self):
        """
        Clear all entries from the cache store.
        """
        raise NotImplementedError()

    @abstractmethod
    async def set_async(self, key: CacheKey, value: Any):
        """
        Asynchronously store a value in the cache.

        :param key: A CacheKey object.
        :param value: The value to store.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_async(self, key: CacheKey) -> Optional[Any]:
        """
        Asynchronously retrieve a value from the cache.

        :param key: A CacheKey object.
        :return: The cached value or None.
        """
        raise NotImplementedError()

    @abstractmethod
    async def remove_async(self, key: CacheKey):
        """
        Asynchronously remove an item from the cache.

        :param key: A CacheKey object.
        """
        raise NotImplementedError()

    @abstractmethod
    async def remove_by_prefixes_async(self, prefixes: List[str]):
        """
        Asynchronously remove cache entries matching the provided prefixes.

        :param prefixes: List of key prefixes.
        """
        raise NotImplementedError()

    @abstractmethod
    async def remove_all_async(self):
        """
        Asynchronously clear all cache entries.
        """
        raise NotImplementedError()


@lru_cache
def _get_disk_cache(dir, size_limit) -> Cache:
    directory = Path(__file__).resolve().parent.parent / dir
    makedirs(directory, exist_ok=True)
    return Cache(directory=directory, size_limit=size_limit)


class DiskCacheStore(CacheKeyService, ICacheStore):
    def __init__(self, config: CacheConfig, settings: CacheConfig):
        super().__init__(settings)
        try:
            self._cache = _get_disk_cache(
                config.diskcache_directory, config.diskcache_size_limit
            )
        except Exception:
            _LOGGER.exception(f"Failed to initialize DiskCache")
            raise

    def set(self, key: CacheKey, value: Any):
        try:
            self._cache.set(key.key, value, expire=key.cache_time)
        except Exception:
            _LOGGER.exception(f"Failed to set cache for key {key.key}")

    def get(self, key: CacheKey) -> Optional[Any]:
        try:
            return self._cache.get(key.key, default=None)
        except Exception:
            _LOGGER.exception(f"Failed to get cache for key {key.key}")
            return None

    def remove(self, key: CacheKey):
        try:
            self._cache.pop(key.key, None)
        except Exception:
            _LOGGER.exception(f"Failed to remove key {key.key}")

    def remove_by_prefixes(self, prefixes: List[str]):
        try:
            for prefix in prefixes:
                for k in list(self._cache.iterkeys()):
                    if isinstance(k, str) and k.startswith(prefix):
                        self._cache.pop(k, None)
        except Exception:
            _LOGGER.exception(f"Failed to remove keys by prefixes {prefixes}")

    def remove_all(self):
        try:
            self._cache.clear()
        except Exception:
            _LOGGER.exception("Failed to clear cache")

    async def set_async(self, key: CacheKey, value: Any):
        try:
            await to_thread(self.set, key, value)
        except Exception:
            _LOGGER.exception(f"[Async] Failed to set cache for key {key.key}")

    async def get_async(self, key: CacheKey) -> Optional[Any]:
        try:
            return await to_thread(self.get, key)
        except Exception:
            _LOGGER.exception(f"[Async] Failed to get cache for key {key.key}")
            return None

    async def remove_async(self, key: CacheKey):
        try:
            await to_thread(self.remove, key)
        except Exception:
            _LOGGER.exception(f"[Async] Failed to remove key {key.key}")

    async def remove_by_prefixes_async(self, prefixes: List[str]):
        try:
            await to_thread(self.remove_by_prefixes, prefixes)
        except Exception as e:
            _LOGGER.exception(f"[Async] Failed to remove keys by prefixes {prefixes}")

    async def remove_all_async(self):
        try:
            await to_thread(self.remove_all)
        except Exception:
            _LOGGER.exception("[Async] Failed to clear cache")


@lru_cache
def _get_redis(sync: bool, url: str, db=0, **kwargs) -> Union[SyncRedis, AsyncRedis]:
    return (
        SyncRedis.from_url(url, db=db or 0, socket_connect_timeout=0.05, **kwargs)
        if sync
        else AsyncRedis.from_url(url, db=db or 0, socket_connect_timeout=0.05, **kwargs)
    )


class RedisCacheStore(CacheKeyService, ICacheStore):
    def __init__(self, setting: CacheConfig, settings: CacheConfig):
        super().__init__(settings)
        try:
            if not setting.redis_url:
                raise ValueError(
                    "Redis URL is required but not provided in cache settings."
                )

            db = setting.redis_db or 0
            self._redis = _get_redis(True, setting.redis_url, db)
            self._redis_async = _get_redis(False, setting.redis_url, db)
        except Exception as e:
            _LOGGER.exception("Failed to initialize Redis connections.")

    def _preprocess(self, obj: Any) -> Any:
        if isinstance(obj, BaseModel):
            return {
                "__t__": "pydantic",
                "class": obj.__class__.__qualname__,
                "module": obj.__class__.__module__,
                "data": obj.model_dump(by_alias=False, exclude_none=True),
            }
        if isinstance(obj, dict):
            return {k: self._preprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._preprocess(v) for v in obj]
        return obj

    def _postprocess(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            if obj.get("__t__") == "pydantic":
                module = import_module(obj["module"])
                cls = getattr(module, obj["class"])
                return cls.model_validate(obj["data"])
            return {k: self._postprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._postprocess(v) for v in obj]
        return obj

    def _serialize(self, value: Any) -> bytes:
        try:
            processed = self._preprocess(value)
            return pickle_dumps(processed, protocol=HIGHEST_PROTOCOL)
        except Exception:
            _LOGGER.exception("Serialization failed.")
            return pickle_dumps(value)

    def _deserialize(self, value: Optional[bytes]) -> Any:
        try:
            if not value:
                return None
            raw = pickle_loads(value)
            return self._postprocess(raw)
        except Exception:
            _LOGGER.exception("Deserialization failed.")
            return pickle_loads(value) if value else None

    def set(self, key: CacheKey, value: Any):
        try:
            self._redis.setex(key.key, key.cache_time, self._serialize(value))
        except Exception:
            _LOGGER.exception(f"Failed to set cache for key: {key.key}")

    def get(self, key: CacheKey) -> Optional[Any]:
        try:
            val = self._redis.get(key.key)
            return self._deserialize(val)  # type: ignore
        except Exception:
            _LOGGER.exception(f"Failed to get cache for key: {key.key}")
            return None

    def remove(self, key: CacheKey):
        try:
            self._redis.delete(key.key)
        except Exception:
            _LOGGER.exception(f"Failed to remove key: {key.key}")

    def remove_by_prefixes(self, prefixes: List[str]):
        try:
            for prefix in prefixes:
                if keys := self._redis.keys(f"{prefix}*"):
                    self._redis.delete(*keys)  # type: ignore
        except Exception:
            _LOGGER.exception(f"Failed to remove keys with prefixes: {prefixes}")

    def remove_all(self):
        try:
            self._redis.flushdb()
        except Exception:
            _LOGGER.exception("Failed to flush Redis database.")

    async def set_async(self, key: CacheKey, value: Any):
        try:
            await self._redis_async.setex(
                key.key, key.cache_time, self._serialize(value)
            )
        except Exception:
            _LOGGER.exception(f"[Async] Failed to set cache for key: {key.key}")

    async def get_async(self, key: CacheKey) -> Optional[Any]:
        try:
            val = await self._redis_async.get(key.key)
            return self._deserialize(val)
        except Exception:
            _LOGGER.exception(f"[Async] Failed to get cache for key: {key.key}")
            return None

    async def remove_async(self, key: CacheKey):
        try:
            await self._redis_async.delete(key.key)
        except Exception:
            _LOGGER.exception(f"[Async] Failed to remove key: {key.key}")

    async def remove_by_prefixes_async(self, prefixes: List[str]):
        try:
            for prefix in prefixes:
                keys = await self._redis_async.keys(f"{prefix}*")
                if keys:
                    await self._redis_async.delete(*keys)
        except Exception:
            _LOGGER.exception(
                f"[Async] Failed to remove keys with prefixes: {prefixes}"
            )

    async def remove_all_async(self):
        try:
            await self._redis_async.flushdb()
        except Exception:
            _LOGGER.exception("[Async] Failed to flush Redis database.")
