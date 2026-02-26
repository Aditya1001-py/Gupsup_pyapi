from abc import ABC, ABCMeta, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, TypeVar
from bson import ObjectId
from fastapi import BackgroundTasks
from pydantic_core import core_schema
from base64 import urlsafe_b64decode, urlsafe_b64encode
from msgpack import packb, unpackb
from importlib import import_module
from hmac import new as hmac_new, compare_digest
from hashlib import sha256
from punq import Container
from .utils import compress_ids, decompress_ids, T, validate_object_id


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
    def container(self) -> Container:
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
    """
    Secure token encoder/decoder using MessagePack and HMAC signatures.

    Handles serialization of complex objects (datetime, enums) to compact,
    URL-safe tokens with optional integrity verification via HMAC-SHA256.
    """

    def __init__(self, hmac_secret: Optional[bytes] = None):
        self.hmac_secret = hmac_secret

    def _preprocess(self, obj: Any) -> Any:
        """
        Converts complex objects to serializable format for token encoding.
        Handles datetime, enum, and ObjectId objects with type preservation metadata.
        """
        if isinstance(obj, dict):
            return {k: self._preprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._preprocess(v) for v in obj]
        if isinstance(obj, datetime):
            return {"__t__": "dt", "v": obj.isoformat()}
        if isinstance(obj, ObjectId):
            return {"__t__": "oid", "v": str(obj)}
        if isinstance(obj, Enum):
            return {
                "__t__": "enum",
                "v": obj.value,
                "c": obj.__class__.__qualname__,
                "m": obj.__class__.__module__,
            }
        return obj

    def _postprocess(self, obj: Any) -> Any:
        """
        Reconstructs complex objects from serialized format during token decoding.
        Restores datetime, ObjectId, and enum objects from their metadata representation.
        """
        if isinstance(obj, dict):
            if obj.get("__t__") == "dt":
                return datetime.fromisoformat(obj["v"])
            if obj.get("__t__") == "oid":
                return ObjectId(obj["v"])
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
        return obj

    def _urlsafe_b64encode(self, data: bytes) -> str:
        return urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    def _urlsafe_b64decode(self, data: str) -> bytes:
        pad = "=" * ((4 - len(data) % 4) % 4)
        return urlsafe_b64decode(data + pad)

    def _sign(self, payload: bytes) -> str:
        """
        Generates HMAC-SHA256 signature for payload integrity verification.
        Returns empty string if no HMAC secret is configured.
        """
        if not self.hmac_secret:
            return ""
        sig = hmac_new(self.hmac_secret, payload, digestmod=sha256).digest()
        return self._urlsafe_b64encode(sig)

    def _verify_signature(self, payload: bytes, signature: str) -> bool:
        """
        Verifies HMAC signature to ensure payload integrity and authenticity.
        Returns True if signature is valid or if no HMAC secret is configured.
        """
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
        Decodes and verifies a token, returning the original data dictionary.
        Returns empty dict on failure, tampering, or invalid signature.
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
    """
    Base class for items that support cursor-based pagination.

    Provides cursor management for efficient pagination through large datasets
    using position markers instead of offset-based pagination.
    """

    @property
    def cursor(self) -> List[Any]:
        if self.__cursor:
            return self.__cursor
        return []

    @cursor.setter
    def cursor(self, value: List[Any]) -> None:
        self.__cursor = value


TPageItem = TypeVar("TPageItem", bound=BasePaginatedItem)


class PaginationToken:
    """
    Manages pagination state and cursor navigation for efficient data traversal.

    Supports bidirectional pagination with cursor tracking, pinned items handling,
    segmented cursors for multi-collection pagination, and custom data conversion
    for maintaining pagination context across requests.

    Features:
    - Regular cursor: for main pagination
    - Pinned cursor: for pinned/prioritized items
    - Segmented cursors: for multi-collection pagination (e.g., online/offline users)
    """

    def __init__(
        self,
        page: int,
        direction: str,
        token: Optional[Dict[str, Any]] = None,
        converters: Optional[Dict[str, Optional[Callable[[Any], T]]]] = None,
    ) -> None:

        if direction not in ("next", "prev"):
            raise ValueError("direction must be 'next' or 'prev'")

        raw: Dict[str, Any] = token or {}

        self.__parsed: Dict[str, Any] = {}
        self.__converters = converters or {}

        self.page = max(1, page)
        self.direction = direction

        self.pinned_ids: List[str] = decompress_ids(raw.get("pids", []))
        self.pinned_done: bool = bool(raw.get("pd", False))

        # Cursor tracking for next/prev navigation (single underscore to work with setattr/getattr)
        self._cursor_next: Optional[List[Any]] = None
        self._cursor_prev: Optional[List[Any]] = None
        self._pinned_cursor_next: Optional[List[Any]] = None
        self._pinned_cursor_prev: Optional[List[Any]] = None

        # Segmented cursors for multi-collection pagination
        self.__segments: Dict[str, Dict[str, Optional[List[Any]]]] = {}

        self.__load_parsed(raw)
        self.__cursor = self.__parse_cursor(raw, "c")
        self.__pinned_cursor = self.__parse_cursor(raw, "pc")
        self.__load_segments(raw)

    def __str__(self) -> str:
        """String representation of PaginationToken for debugging and logging."""
        parts = [
            f"PaginationToken(page={self.page}",
            f"direction={self.direction}",
        ]

        if self.__cursor:
            parts.append(f"cursor={self.__cursor}")
        if self.__pinned_cursor:
            parts.append(f"pinned_cursor={self.__pinned_cursor}")
        if self.pinned_ids:
            parts.append(f"pinned_ids={len(self.pinned_ids)} items")
        if self.pinned_done:
            parts.append(f"pinned_done={self.pinned_done}")
        if self.__segments:
            segment_info = {k: bool(v.get("c")) for k, v in self.__segments.items()}
            parts.append(f"segments={segment_info}")
        if self.__parsed:
            parts.append(f"data={self.__parsed}")

        return ", ".join(parts) + ")"

    def __repr__(self) -> str:
        """Detailed representation of PaginationToken for debugging."""
        return self.__str__()

    def __load_segments(self, raw: Dict[str, Any]) -> None:
        """Load segmented cursors from token payload."""
        segments_data = raw.get("s", {})
        if not isinstance(segments_data, dict):
            return

        for segment_name, segment_cursors in segments_data.items():
            if not isinstance(segment_cursors, dict):
                continue

            self.__segments[segment_name] = {
                "c": self.__parse_cursor(segment_cursors, "c"),
                "cn": self.__parse_cursor(segment_cursors, "cn"),
                "cp": self.__parse_cursor(segment_cursors, "cp"),
            }

    def __load_parsed(self, raw: Dict[str, Any]) -> None:
        for key, value in raw.items():
            converter = self.__converters.get(key)
            if converter:
                try:
                    self.__parsed[key] = converter(value)
                except Exception:
                    self.__parsed[key] = value
            else:
                self.__parsed[key] = value

    def __parse_cursor(self, raw: Dict[str, Any], key: str) -> List[Any]:
        raw_cursor = raw.get(key)
        if raw_cursor is None:
            return []
        if not isinstance(raw_cursor, list):
            raise ValueError(f"Invalid cursor format for key '{key}'")
        return raw_cursor

    def get(self, key: str, _type: type[T]) -> Optional[T]:
        val = self.__parsed.get(key)
        if val is None:
            return None

        if isinstance(val, _type):
            return val

        try:
            return _type(val)  # type: ignore
        except Exception:
            return None

    def set(self, key: str, value: Any) -> None:
        self.__parsed[key] = value

    def move_next(self) -> None:
        """Safely increment page number for next page navigation."""
        self.page += 1

    def move_prev(self) -> None:
        """Safely decrement page number for previous page navigation, minimum page is 1."""
        self.page = max(1, self.page - 1)

    def update_cursor(
        self,
        items: List[TPageItem],
        pinned: bool = False,
        segment: Optional[str] = None,
    ) -> None:
        if not items:
            return

        # Priority: segment > pinned/normal
        if segment:
            if segment not in self.__segments:
                self.__segments[segment] = {"c": [], "cn": None, "cp": None}

            seg = self.__segments[segment]
            if seg["cn"] is None and items[-1].cursor:
                seg["cn"] = list(items[-1].cursor)
            if seg["cp"] is None and items[0].cursor:
                seg["cp"] = list(items[0].cursor)
            return

        prefix = "_pinned_cursor" if pinned else "_cursor"

        next_cursor = items[-1].cursor
        if (
            next_cursor
            and all(v is not None for v in next_cursor)
            and getattr(self, f"{prefix}_next", None) is None
        ):
            setattr(self, f"{prefix}_next", list(next_cursor))

        prev_cursor = items[0].cursor
        if (
            prev_cursor
            and all(v is not None for v in prev_cursor)
            and getattr(self, f"{prefix}_prev", None) is None
        ):
            setattr(self, f"{prefix}_prev", list(prev_cursor))

    def has_cursor(self, pinned: bool = False, segment: Optional[str] = None) -> bool:
        # Priority: segment > pinned/normal
        if segment:
            if segment not in self.__segments:
                return False
            cursor = self.__segments[segment].get("c", [])
            return bool(cursor) and all(item is not None for item in cursor)

        cursor = self.__pinned_cursor if pinned else self.__cursor
        return bool(cursor) and all(item is not None for item in cursor)

    def get_cursor(
        self,
        keys: List[str],
        pinned: bool = False,
        segment: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        # Priority: segment > pinned/normal
        if segment:
            if segment not in self.__segments:
                return None
            cursor_items = self.__segments[segment].get("c", [])
        else:
            cursor_items = self.__pinned_cursor if pinned else self.__cursor

        if not cursor_items or any(x is None for x in cursor_items):
            return None

        if len(keys) != len(cursor_items):
            raise ValueError("Cursor length does not match sort keys")

        return dict(zip(keys, cursor_items))

    def get_payload(self, direction: str = "next") -> Optional[Dict[str, Any]]:
        if direction not in ("next", "prev"):
            raise ValueError("direction must be 'next' or 'prev'")

        token_data: Dict[str, Any] = {}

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
            pinned_cursor = self.__pinned_cursor

        if pinned_cursor is not None:
            token_data["pc"] = pinned_cursor

        # Add segmented cursors
        if self.__segments:
            seg_payload: Dict[str, Dict[str, Any]] = {}

            for seg_name, seg_data in self.__segments.items():
                seg_cursor = (
                    seg_data.get("cn") if direction == "next" else seg_data.get("cp")
                )

                if direction == self.direction and seg_cursor is None:
                    seg_cursor = seg_data.get("c")

                if seg_cursor is not None:
                    seg_payload[seg_name] = {
                        "c": seg_cursor,
                        "cn": seg_data.get("cn"),
                        "cp": seg_data.get("cp"),
                    }

            if seg_payload:
                token_data["s"] = seg_payload

        for k, v in self.__parsed.items():
            if v is not None and k not in token_data:
                token_data[k] = v

        token_data = {k: v for k, v in token_data.items() if v is not None}

        return token_data or None
