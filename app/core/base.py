from abc import ABC, ABCMeta, abstractmethod
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import datetime
from enum import Enum
from hashlib import sha256
from hmac import new as hmac_new, compare_digest
from importlib import import_module
from typing import Any, Callable, Dict, List, Optional, TypeVar, TYPE_CHECKING

from bson import ObjectId
from fastapi import BackgroundTasks
from msgpack import packb, unpackb
from pydantic_core import core_schema

from .utils import compress_ids, decompress_ids, validate_object_id, T


if TYPE_CHECKING:
    from ..container import Container

class UniqueId(ObjectId):
    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source_type: Any, _handler: Any
    ) -> core_schema.CoreSchema:
        return core_schema.json_or_python_schema(
            # JSON input: accept only string
            json_schema=core_schema.str_schema(pattern="^[a-fA-F0-9]{24}$"),
            # Python input: accept ObjectId or string validated
            python_schema=core_schema.union_schema(
                [
                    core_schema.is_instance_schema(ObjectId),
                    core_schema.no_info_plain_validator_function(validate_object_id),
                ]
            ),
            # JSON output: always serialize to string
            serialization=core_schema.plain_serializer_function_ser_schema(
                lambda x: str(x), when_used="json-unless-none"
            ),
        )

    @staticmethod
    def empty() -> "UniqueId":
        return UniqueId("000000000000000000000000")

    def is_empty(self) -> bool:
        return str(self) == "000000000000000000000000"


class HandlerMeta(ABCMeta):
    """
    Metaclass for automatically registering handler classes.

    This metaclass tracks all non-abstract handler classes that use it,
    storing them in the `registered_handlers` list. Useful for auto-discovery
    in CQRS and DI setups.

    Attributes:
      registered_handlers (list[type]): Stores all registered concrete handler classes.

    Methods:
      __new__: Called when a new handler class is defined. It registers
               the class unless it's abstract or a base handler.
    """
    registered_handlers: list[type] = []

    def __new__(
        mcs, name: str, bases: tuple[type, ...], namespace: dict[str, Any]
    ) -> type:
        handler_class = super().__new__(mcs, name, bases, namespace)

        # Avoid registering abstract base classes
        if not namespace.get("__abstract__", False) and not name.startswith("Base"):
            mcs.registered_handlers.append(handler_class)

        return handler_class


class BaseCommandHandler(ABC, metaclass=HandlerMeta):
    """
    Abstract base class for all Command Handlers.

    A CommandHandler performs a state-changing operation (write).
    All command handler subclasses must implement the `handle` method.
    """

    __abstract__ = True

    @abstractmethod
    async def handle(self, command: Any) -> Any:
        """
        Execute the command logic.

        Args:
          command (Any): Command object containing input data.

        Returns:
          Any: Result or acknowledgment of the operation.
        """
        raise NotImplementedError()

    @property
    def tasks(self) -> BackgroundTasks:
        if not hasattr(self, "_tasks"):
            raise AttributeError("Background tasks not set.")
        return self._tasks

    @tasks.setter
    def tasks(self, _tasks: BackgroundTasks) -> None:
        self._tasks = _tasks

    @property
    def container(self) -> "Container":
        if not hasattr(self, "_container"):
            raise AttributeError("Dependency injection container not set.")
        return self._container

    @container.setter
    def container(self, container: Container) -> None:
        self._container = container


class BaseQueryHandler(ABC, metaclass=HandlerMeta):
    """
    Abstract base class for all Query Handlers.

    A QueryHandler performs a read-only operation and must not change state.
    All query handler subclasses must implement the `handle` method.
    """

    __abstract__ = True

    @abstractmethod
    async def handle(self, query: Any) -> Any:
        """
        Execute the query logic.

        Args:
          query (Any): Query object containing filter or lookup parameters.

        Returns:
          Any: Data result returned from the read operation.
        """
        raise NotImplementedError()

    @property
    def tasks(self) -> BackgroundTasks:
        return self._tasks

    @tasks.setter
    def tasks(self, _tasks: BackgroundTasks) -> None:
        self._tasks = _tasks


class TokenCodec:

    def __init__(self, hmac_secret: Optional[bytes] = None):
        self.hmac_secret = hmac_secret

    def _preprocess(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            return {k: self._preprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._preprocess(v) for v in obj]
        if isinstance(obj, datetime):
            return {"__t__": "dt", "v": obj.isoformat()}
        if isinstance(obj, Enum):
            return {
                "__t__": "enum",
                "v": obj.value,
                "c": obj.__class__.__qualname__,
                "m": obj.__class__.__module__,
            }
        return obj

    def _postprocess(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            if obj.get("__t__") == "dt":
                return datetime.fromisoformat(obj["v"])
            if obj.get("__t__") == "enum":
                try:
                    module = import_module(obj["m"])
                    enum_cls = getattr(module, obj["c"])
                    return enum_cls(obj["v"])
                except Exception:
                    return obj["v"]
            return {k: self._postprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._postprocess(v) for v in obj]
        return obj

    def _urlsafe_b64encode(self, data: bytes) -> str:
        return urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    def _urlsafe_b64decode(self, data: str) -> bytes:
        pad = "=" * ((4 - len(data) % 4) % 4)
        return urlsafe_b64decode(data + pad)

    def _sign(self, payload: bytes) -> str:
        if not self.hmac_secret:
            return ""
        sig = hmac_new(self.hmac_secret, payload, digestmod=sha256).digest()
        return self._urlsafe_b64encode(sig)

    def _verify_signature(self, payload: bytes, signature: str) -> bool:
        if not self.hmac_secret:
            return True  # nothing to verify
        expected = self._sign(payload)
        return compare_digest(expected, signature)

    def encode_token(self, data: Dict[str, Any]) -> Optional[str]:
        """
        Returns token. If hmac_secret is provided it returns: payload.signature
        Otherwise just payload (base64url).
        """
        try:
            compact_data = self._preprocess(data)
            packed = packb(compact_data, use_bin_type=True)
            token_body = self._urlsafe_b64encode(packed)  # type: ignore
            if self.hmac_secret:
                signature = self._sign(packed)  # type: ignore
                return f"{token_body}.{signature}"
            return token_body
        except Exception:
            return None

    def decode_token(self, token: str) -> Dict[str, Any]:
        """
        Returns the decoded dict; returns empty dict on failure or tampering.
        """
        try:
            if self.hmac_secret and "." in token:
                token_body, signature = token.rsplit(".", 1)
            else:
                token_body, signature = token, ""

            packed = self._urlsafe_b64decode(token_body)
            if not self._verify_signature(packed, signature):
                return {}  # signature mismatch

            raw_data = unpackb(packed, raw=False)
            return self._postprocess(raw_data)
        except Exception:
            return {}


class BasePaginatedItem:
    @property
    def cursor(self) -> List[Any]:
        if self._cursor:
            return self._cursor
        return []

    @cursor.setter
    def cursor(self, value: List[Any]) -> None:
        self._cursor = value


TPageItem = TypeVar("TPageItem", bound=BasePaginatedItem)


class PaginationToken:
    def __init__(
        self,
        page: int,
        direction: str,
        token: Optional[Dict[str, Any]] = None,
        converters: Optional[Dict[str, Optional[Callable[[Any], T]]]] = None,
    ) -> None:

        raw: Dict[str, Any] = token or {}

        self._parsed: Dict[str, Any] = {}
        self._converters = converters or {}

        self.page = page
        self.direction = direction
        self.pinned_ids: List[str] = decompress_ids(str(raw.get("pids", [])))
        self.pinned_done: bool = bool(raw.get("pd", False))

        self._cursor_next: Optional[List[Any]] = None
        self._cursor_prev: Optional[List[Any]] = None
        self._pinned_cursor_next: Optional[List[Any]] = None
        self._pinned_cursor_prev: Optional[List[Any]] = None

        self._load_parsed(raw)
        self._cursor = self._parse_cursor(raw, "c")
        self._pinned_cursor = self._parse_cursor(raw, "pc")

    def _load_parsed(self, raw: Dict[str, Any]) -> None:
        """Load raw keys into parsed dict, applying converters if available."""
        for key, value in raw.items():
            converter = self._converters.get(key)
            if converter:
                try:
                    self._parsed[key] = converter(value)
                except Exception:
                    self._parsed[key] = value
            else:
                self._parsed[key] = value

    def _parse_cursor(self, raw: Dict[str, Any], key: str) -> List[Any]:
        raw_cursor = raw.get(key, [])
        return list(raw_cursor) if isinstance(raw_cursor, list) else []

    def get(self, key: str, _type: type[T]) -> Optional[T]:
        """Get parsed value as type T, if available."""
        val = self._parsed.get(key)
        if val is None:
            return None

        if isinstance(val, _type):
            return val

        try:
            return _type(val)  # type: ignore
        except Exception:
            return None

    def set(self, key: str, value: Any) -> None:
        """Set a value in _parsed dict."""
        self._parsed[key] = value

    def update_cursor(
        self,
        items: List[TPageItem],
        pinned: bool = False,
    ) -> None:
        if not items:
            return

        prefix = "_pinned_cursor" if pinned else "_cursor"

        next_cursor = items[-1].cursor
        if next_cursor and all(v is not None for v in next_cursor):
            setattr(self, f"{prefix}_next", list(next_cursor))

        prev_cursor = items[0].cursor
        if prev_cursor and all(v is not None for v in prev_cursor):
            setattr(self, f"{prefix}_prev", list(prev_cursor))

    def has_cursor(self, pinned: bool = False) -> bool:
        """Check if all cursor items are not None."""
        cursor = self._pinned_cursor if pinned else self._cursor
        return bool(cursor) and all(item is not None for item in cursor)

    def get_cursor(
        self,
        keys: List[str],
        pinned: bool = False,
    ) -> Optional[Dict[str, Any]]:

        cursor_items = self._pinned_cursor if pinned else self._cursor
        if any(x is None for x in cursor_items):
            return None

        if len(keys) != len(cursor_items):
            return None

        return dict(zip(keys, cursor_items))

    def get_payload(self, direction: str = "next") -> Optional[Dict[str, Any]]:
        token_data: Dict[str, Any] = {}

        # include pinned info only if we have pinned ids
        if self.pinned_ids:
            token_data["pids"] = compress_ids(self.pinned_ids)
            token_data["pd"] = self.pinned_done

        cursor = self._cursor_next if direction == "next" else self._cursor_prev
        if cursor is not None:
            token_data["c"] = cursor

        pinned_cursor = (
            self._pinned_cursor_next
            if direction == "next"
            else self._pinned_cursor_prev
        )
        if direction == self.direction and pinned_cursor is None:
            pinned_cursor = self._pinned_cursor
        if pinned_cursor is not None:
            token_data["pc"] = pinned_cursor

        # Add parsed values if not None and not already present
        for k, v in self._parsed.items():
            if v is not None and k not in token_data:
                token_data[k] = v

        # Remove any lingering None values
        token_data = {k: v for k, v in token_data.items() if v is not None}

        return token_data or None
