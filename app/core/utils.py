from decimal import Decimal
from enum import Enum
from io import BytesIO
from hashlib import sha1
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from logging import Logger
from PIL import Image as PilImage
from mimetypes import guess_extension
from asyncio import sleep as asyncio_sleep
from datetime import date, datetime, time, timedelta, timezone
from random import choice as random_choice, uniform as random_uniform
from typing import Any, Callable, Dict, List, Optional, Tuple, Type, TypeVar, Union
from bson import ObjectId
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
from cryptography.fernet import Fernet
from base64 import urlsafe_b64decode, b64decode, urlsafe_b64encode
from dataclasses_json import config as dataclasses_json_property_config
from pymongo import ASCENDING, DESCENDING
from zlib import compress, decompress


T = TypeVar("T")
TENUM = TypeVar("TENUM", bound=Enum)
DEFAULT_OFFSET = timedelta(hours=5, minutes=30)
DIGITS = "0123456789"
ASCII_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def parse_enum(
    enum_cls: Type[TENUM], val: str | int, fallback: Optional[TENUM] = None
) -> TENUM:
    """
    Generic function to get an Enum member from a string or integer value, case insensitive.

    Args:
      enum_cls (Type[TENUM]): The Enum class to parse.
      val (str | int): The string or integer value to match against the Enum.
      fallback (Optional[TENUM]): An optional fallback Enum value to return if no match is found.

    Returns:
      TENUM: The matching Enum member.

    Raises:
      ValueError: If the value does not match any Enum member and no fallback is provided.
    """
    if val is None:
        return fallback

    try:
        for member in enum_cls:
            if member.value == val or str(member.value).lower() == str(val).lower():
                return member
            if member.name.lower() == str(val).lower():
                return member
    except Exception:
        pass

    if fallback is not None:
        return fallback

    raise ValueError(f"Invalid value '{val}' for enum {enum_cls.__name__}")


def parse_bool(val: Any, fallback: Optional[bool] = None) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, int):
        return val == 1
    if isinstance(val, str):
        val = val.strip().lower()
        if val in ["true", "1", "yes"]:
            return True
        elif val in ["false", "0", "no"]:
            return False
    if fallback is not None:
        return fallback
    raise ValueError(f"Invalid value '{val}' cannot be converted to bool.")


def parse_int(val: Any, fallback: Optional[int] = None) -> int:
    try:
        return int(val)
    except (ValueError, TypeError):
        if fallback is not None:
            return fallback
        raise ValueError(f"Invalid value '{val}' cannot be converted to int.")


def parse_float(val: Any, fallback: Optional[float] = None) -> float:
    try:
        return float(val)
    except (ValueError, TypeError):
        if fallback is not None:
            return fallback
    raise ValueError(f"Invalid value '{val}' cannot be converted to float.")


def parse_datetime(
    val: Any,
    fallback: Optional[datetime] = None,
    fmt: Optional[str] = "%Y-%m-%d %H:%M:%S",
    tz: Optional[str] = None,
) -> datetime:
    try:
        # Prepare tzinfo (prefer provided tz, fallback to UTC)
        try:
            tzinfo = ZoneInfo(tz or "UTC")
        except ZoneInfoNotFoundError:
            tzinfo = ZoneInfo("UTC")

        # Already a datetime
        if isinstance(val, datetime):
            return val if val.tzinfo is not None else val.replace(tzinfo=tzinfo)

        # Unix timestamp: seconds / milliseconds / microseconds
        if isinstance(val, (int, float)):
            ts = float(val)
            ats = abs(ts)
            if ats >= 1e14:  # microseconds
                ts /= 1e6
            elif ats >= 1e11:  # milliseconds
                ts /= 1e3
            return datetime.fromtimestamp(ts, tz=tzinfo)

        # String: try given fmt, then ISO 8601
        if isinstance(val, str):
            dt = None
            if fmt:
                try:
                    dt = datetime.strptime(val, fmt)
                except ValueError:
                    pass
            if dt is None:
                try:
                    dt = datetime.fromisoformat(val)
                except ValueError as e:
                    raise ValueError(
                        f"String '{val}' does not match fmt '{fmt}' or ISO 8601"
                    ) from e
            return dt if dt.tzinfo is not None else dt.replace(tzinfo=tzinfo)

        # Unsupported type
        raise TypeError(f"Unsupported type: {type(val).__name__}")

    except (ValueError, TypeError) as e:
        if fallback is not None:
            return fallback
        raise ValueError(f"Invalid value '{val}' cannot be converted to datetime. {e}")


def generate_otp(length: int) -> str:
    """Generate a random string of digits only.

    Args:
      length (int): Length of the OTP to be generated.

    Returns:
      str: Random numeric string of the specified length.
    """
    if length <= 0:
        return ""

    # Define the characters to choose from (digits only)
    otp = "".join(random_choice(DIGITS) for _ in range(length))
    return otp


def generate_str(length: int) -> str:
    """Generate a random alphanumeric string of fixed length.

    Args:
      length (int): Length of the string to be generated.

    Returns:
      str: Random alphanumeric string of the specified length.
    """
    if length <= 0:
        return ""

    characters = ASCII_LETTERS + DIGITS  # includes A-Z, a-z, 0-9
    random_string = "".join(random_choice(characters) for _ in range(length))
    return random_string


def json_to_type(cls: Type[T], json_str: str) -> T:
    """
    Converts a JSON string into an instance of the specified dataclass.

    Args:
      cls (Type[T]): The dataclass with DataClassJsonMixin to instantiate.
      json_str (str): The JSON string to convert.

    Returns:
      T: An instance of the specified dataclass.
    """
    return cls.from_json(json_str)  # type: ignore


def type_to_json(instance: object) -> str:
    """
    Converts an instance of a dataclass to a JSON string.

    Args:
      instance (T): The dataclass instance to convert.

    Returns:
      str: The JSON string representation of the instance.
    """
    return instance.to_json()  # type: ignore


def ensure_valid_id(identifier: str, field_name: str = "Id") -> bool:
    """
    Validates if the given identifier is valid.
    Args:
        identifier (str): The ID to validate.
        field_name (str): The name of the field being validated for better error messages.
    Returns:
        bool: True if the identifier is valid.
    Raises:
        ValueError: If the identifier is invalid.
    """
    if not identifier or len(identifier) != 24:
        raise ValueError(f"Please provide a valid {field_name}.")
    return True


def hash_string(input: str) -> str:
    if not input.strip():
        return input
    sh = sha1()
    sh.update(input.encode("utf-8"))
    return sh.hexdigest()


def generate_key(password: str) -> bytes:
    """
    Derives a cryptographic key from a password.
    Args:
      password (str): The password to derive the key from.
    Returns:
      bytes: A 32-byte encryption key.
    """
    salt = b"static_salt_value"  # Use a constant salt value for simplicity
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
        backend=default_backend(),
    )
    return urlsafe_b64encode(kdf.derive(password.encode()))


def encrypt_message(message: str, password: str) -> str:
    """
    Encrypts a message using a password.
    Args:
      message (str): The plaintext message to encrypt.
      password (str): The password for encryption.
    Returns:
      str: The encrypted message in Base64 format.
    """
    if not message:
        return message

    key = generate_key(password)
    fernet = Fernet(key)
    encrypted_message = fernet.encrypt(message.encode())
    # return urlsafe_b64encode(encrypted_message).decode()
    return encrypted_message.decode()


def decrypt_message(encrypted_message: str, password: str) -> str:
    """
    Decrypts an encrypted message using a password.
    Args:
      encrypted_message (str): The Base64-encoded encrypted message to decrypt.
      password (str): The password used for decryption.
    Returns:
      str: Decrypted plaintext message.
    """
    if not encrypted_message:
        return encrypted_message

    key = generate_key(password)
    fernet = Fernet(key)
    # encrypted_bytes = urlsafe_b64decode(encrypted_message)
    return fernet.decrypt(encrypted_message).decode()


def base64_img_to_bytes(
    base64_image: str, has_mime: bool = True
) -> Tuple[BytesIO, str]:
    """
    Convert a Base64 encoded image string to a BytesIO object and extract its file extension.
    """
    try:
        if has_mime:
            if ";base64," not in base64_image:
                raise ValueError("Invalid Base64 image string with MIME type.")
            mime_part, base64_data = base64_image.split(";base64,")
            extension = mime_part.split("/")[-1]
        else:
            base64_data = base64_image
            extension = "unknown"

        _data = b64decode(base64_data)
        return BytesIO(_data), extension
    except Exception as e:
        raise ValueError(f"Failed to process Base64 image: {str(e)}")


def get_extension_from_mimetype(mime_type: str) -> str:
    """
    Get the file extension for a given MIME type.
    """
    try:
        extension = guess_extension(mime_type)
        if extension:
            return extension.lstrip(".")
        else:
            raise ValueError(f"Unknown MIME type: {mime_type}")
    except Exception as e:
        raise ValueError(f"Failed to get extension: {str(e)}")


def remove_image_bg(stream: BytesIO) -> Tuple[bool, Union[BytesIO, str]]:
    try:
        if not stream or not isinstance(stream, BytesIO):
            return False, "Invalid input: stream must be a BytesIO object."

        stream.seek(0)
        input_bytes = stream.read()
        if not input_bytes:
            return False, "The stream is empty."

        # 🐢 Lazy import rembg only when needed
        from rembg import remove

        output_bytes = remove(input_bytes)
        return True, BytesIO(output_bytes)  # type: ignore

    except Exception as e:
        return False, str(e)


def compress_image(
    stream: BytesIO,
    max_size_kb: int = 200,
    min_quality: int = 30,
    reduce_png_res: bool = False,
) -> Tuple[bool, Union[BytesIO, str]]:
    """
    Compress an image in memory to ensure it's under max_size_kb.
    Handles both PNG (lossless) and JPEG (lossy) formats.

    Args:
      stream (BytesIO): Input image as a BytesIO object.
      max_size_kb (int): Maximum allowed size in kilobytes.
      min_quality (int): Minimum quality for JPEG compression.
      reduce_png_res (bool): Whether to resize PNG images if they exceed the size limit.

    Returns:
      Tuple[bool, Union[BytesIO, str]]: (Success flag, Compressed BytesIO or error message)
    """
    try:
        img = PilImage.open(stream)
        if img.mode not in ("RGBA", "LA"):
            img = img.convert("RGBA")
        compressed = BytesIO()

        # Handle PNG Compression
        if img.format == "PNG":
            img.save(compressed, format="PNG", optimize=True)
            size_kb = len(compressed.getvalue()) / 1024

            # Optionally resize PNG if size exceeds max_size_kb
            while size_kb > max_size_kb:
                if not reduce_png_res:
                    break
                width, height = img.size
                scale_factor = (max_size_kb / size_kb) ** 0.5  # Dynamic scaling factor
                img = img.resize(
                    (int(width * scale_factor), int(height * scale_factor))
                )

                compressed = BytesIO()
                img.save(compressed, format="PNG", optimize=True)
                size_kb = len(compressed.getvalue()) / 1024

        # Handle JPEG Compression
        else:
            quality = 85  # Start quality
            while True:
                compressed.seek(0)
                img.convert("RGB").save(
                    compressed, format="JPEG", optimize=True, quality=quality
                )
                size_kb = len(compressed.getvalue()) / 1024
                if size_kb <= max_size_kb or quality <= min_quality:
                    break
                quality -= 5

        compressed.seek(0)
        return True, compressed

    except Exception as e:
        return False, f"Compression failed:{str(e)}"


def to_utc(value: Union[int, datetime], offset: timedelta = DEFAULT_OFFSET) -> datetime:
    tz = timezone(offset)

    if isinstance(value, int):
        _datetime = datetime.fromtimestamp(value, tz=tz)
    elif isinstance(value, datetime):
        if value.tzinfo is None:
            _datetime = value.replace(tzinfo=tz)
        else:
            _datetime = value
    else:
        raise TypeError("Input must be an int (timestamp) or datetime.")

    return _datetime.astimezone(timezone.utc)


def from_utc(value: datetime, offset: timedelta = DEFAULT_OFFSET) -> datetime:
    if not isinstance(value, datetime):
        raise TypeError("Input must be a datetime instance.")

    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone(offset))


def convert_image_to_webp(
    stream: BytesIO,
    quality: int = 80,
    resolution: Optional[Tuple[int, int]] = None,
    optimize: bool = True,
) -> Tuple[bool, Union[BytesIO, str]]:
    """
    Compress an image to WebP format and return as BytesIO.

    Args:
      stream (BytesIO): Input image as a BytesIO object.
      quality (int): Compression quality (0-100).
      resolution (Optional[Tuple[int, int]]): Resize the image to (width, height).
      optimize (bool): Whether to optimize for better compression.

    Returns:
      Tuple[bool, Union[BytesIO, str]]: (Success flag, Compressed BytesIO or error message)
    """
    try:
        stream.seek(0)
        with PilImage.open(stream) as img:
            if resolution:
                img = img.resize(resolution, PilImage.Resampling.LANCZOS)

            # Prepare an output BytesIO object
            output_image = BytesIO()

            # Check if the image has an alpha channel (transparency)
            if img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            ):
                img = img.convert("RGBA")  # Ensure the image is in RGBA mode
                img.save(
                    output_image,
                    "webp",
                    quality=quality,
                    lossless=False,
                    optimize=optimize,
                    method=6,
                )
            else:
                img = img.convert("RGB")  # For non-transparent images
                img.save(
                    output_image, "webp", quality=quality, optimize=optimize, method=6
                )

            # Ensure the output BytesIO stream is ready for reading
            output_image.seek(0)
            return True, output_image

    except Exception as e:
        return False, f"Error during WebP compression: {str(e)}"


def enum_dataclass_json_config(enum_type: Type[TENUM]):
    """Helper function to serialize Enums as value instead of names"""
    return dataclasses_json_property_config(
        encoder=lambda x: x.value if x is not None else None,  # Store as value, or None
        decoder=lambda value: (
            enum_type(value) if value is not None else None
        ),  # Convert back from value, or None
    )


def datetime_now(tz: timezone = timezone.utc) -> datetime:
    return datetime.now(tz=tz)


def run_catching(
    fn: Callable, *args, logger: Optional[Logger] = None, **kwargs
) -> Optional[Any]:
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        if logger:
            logger.exception(
                f"An error occurred while executing '{fn.__name__}'",
                extra={"args": args, "kwargs": kwargs},
            )
        return None


async def run_catching_async(
    fn: Callable, *args, logger: Optional[Logger] = None, **kwargs
) -> Optional[Any]:
    try:
        return await fn(*args, **kwargs)
    except Exception as e:
        if logger:
            logger.exception(
                f"An error occurred while executing '{fn.__name__}'",
                extra={"args": args, "kwargs": kwargs},
            )
        return None


def get_valid_list(
    value: Any, item_type: Type[T], fallback: Optional[List[T]] = None
) -> Optional[List[T]]:
    """
    Validates whether the given value is a list or tuple of items of the specified type.
    Returns the filtered list if valid, or the fallback if provided. Returns None if both fail.

    Args:
      value (Any): Input to validate.
      item_type (Type[T]): Expected type of each item.
      fallback (Optional[List[T]]): List to return if validation fails.

    Returns:
      Optional[List[T]]: A list of valid items, the fallback, or None.
    """
    if isinstance(value, (list, tuple)):
        filtered = [item for item in value if isinstance(item, item_type)]
        return filtered if filtered else fallback
    return fallback


def json_default(obj):
    if isinstance(obj, datetime):
        return {"__type__": "datetime", "value": obj.isoformat()}
    if isinstance(obj, date):
        return {"__type__": "date", "value": obj.isoformat()}
    if isinstance(obj, time):
        return {"__type__": "time", "value": obj.isoformat()}
    if isinstance(obj, UUID):
        return {"__type__": "uuid", "value": str(obj)}
    if isinstance(obj, Decimal):
        return {"__type__": "decimal", "value": str(obj)}
    if isinstance(obj, Enum):
        return {
            "__type__": "enum",
            "value": obj.value,
            "enum_class": obj.__class__.__name__,
        }
    raise TypeError(f"Type {type(obj)} is not JSON serializable")


def json_object_hook(obj):
    if "__type__" not in obj:
        return obj

    type_ = obj["__type__"]
    value = obj["value"]

    if type_ == "datetime":
        return datetime.fromisoformat(value)
    if type_ == "date":
        return date.fromisoformat(value)
    if type_ == "time":
        return time.fromisoformat(value)
    if type_ == "uuid":
        return UUID(value)
    if type_ == "decimal":
        return Decimal(value)
    if type_ == "enum":
        # You can optionally rehydrate enum if needed and if enum_class is known.
        return value  # Keep it as raw value or override this with logic

    return obj


def base62_encode(num: int) -> str:
    base = len(ASCII_LETTERS)
    encoded = []
    while num > 0:
        num, rem = divmod(num, base)
        encoded.append(ASCII_LETTERS[rem])
    return "".join(reversed(encoded))


def get_short_id(value: Optional[Union[UUID, ObjectId]] = None) -> str:
    if value is None:
        value = uuid4()

    if isinstance(value, UUID):
        num = int.from_bytes(value.bytes, byteorder="big")
    elif isinstance(value, ObjectId):
        num = int.from_bytes(value.binary, byteorder="big")
    else:
        raise TypeError("Value must be a UUID or ObjectId")

    return base62_encode(num)[:11]


def build_cursor_paging(
    direction: str,  # "next" or "prev"
    sort_spec: List[Tuple[str, int]],
    tie_breakers: List[Tuple[str, int]],
    cursor: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[Tuple[str, int]]]:
    """
    Build MongoDB filter and sort for cursor-based pagination with arbitrary sort keys
    and deterministic tie-breakers.

    Args:
      direction: "next" to move forward in canonical order, "prev" to move backward.
      sort_spec: Canonical ordering definition, e.g. [("created", DESCENDING)].
      tie_breakers: Additional fields to ensure deterministic ordering, e.g. [("_id", DESCENDING)].
      cursor: Dict containing the fields used in sort_spec and tie_breakers, from last item of previous page.

    Returns:
      (filter_dict, sort_order):
        filter_dict: MongoDB filter to apply cursor boundary.
        sort_order: MongoDB sort order for query. For "prev", you must reverse
                    the fetched results to restore canonical order.
    """
    if direction not in ("next", "prev"):
        raise ValueError("direction must be 'next' or 'prev'")

    full_keys = sort_spec + tie_breakers
    base_filter: Dict[str, Any] = {}

    if cursor:
        or_conds = []
        for i in range(len(full_keys)):
            prefix_eq = {full_keys[j][0]: cursor[full_keys[j][0]] for j in range(i)}
            key, order = full_keys[i]
            val = cursor[key]

            if direction == "next":
                op = "$gt" if order == ASCENDING else "$lt"
            else:  # prev
                op = "$lt" if order == ASCENDING else "$gt"

            cond = {**prefix_eq, key: {op: val}}
            or_conds.append(cond)

        base_filter = {"$or": or_conds}

    if direction == "next":
        sort_order = full_keys
    else:
        reverse_dir = lambda d: ASCENDING if d == DESCENDING else DESCENDING
        sort_order = [(k, reverse_dir(d)) for k, d in full_keys]

    return base_filter, sort_order


def compress_ids(ids: List[str]) -> str:
    if not ids:
        return ""
    joined = ",".join(ids).encode("utf-8")
    compressed = compress(joined, level=9)
    return urlsafe_b64encode(compressed).decode("utf-8")


def decompress_ids(data: str) -> List[str]:
    if not data:
        return []
    try:
        compressed = urlsafe_b64decode(data.encode("utf-8"))
        decompressed = decompress(compressed).decode("utf-8")
        return decompressed.split(",")
    except Exception:
        return []


async def sleep_random_async(max_seconds: int = 10):
    delay = random_uniform(0, max_seconds)
    await asyncio_sleep(delay)
    return delay
