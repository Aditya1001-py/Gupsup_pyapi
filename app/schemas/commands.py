from base64 import b64decode
from typing import Any, Optional, Self
from pydantic import (
    Field,
    PrivateAttr,
    model_validator,
)
from .base import (
    BaseRequestModel,
    PaginatedModel,
    PaginatedTokenModel,
    ByIdModel,
    ByIdCacheableModel,
    ByLanguageIdModel,
    ByLanguageIdCacheableModel,
)


class BaseCommand(BaseRequestModel):
    """
    Base class for **command models**.

    Use this for DTOs representing **POST/PUT/PATCH request bodies**.
    Inherits all configuration from `BaseRequestModel`.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class BaseImageUploadCommand(BaseCommand):
    """
    Base class for handling image upload via Base64 encoding.

    Validates:
      - The MIME type is among the allowed image types.
      - The Base64 string is valid and decodes successfully.
      - The decoded image size does not exceed 2 MB.

    Attributes:
        mime_type (str): The MIME type of the image (e.g., 'image/jpeg').
        base64_image (str): The Base64-encoded string of the image.

    Raises:
        ValueError: If MIME type is invalid, Base64 is malformed, or size exceeds 2MB.
    """

    _MAX_SIZE_BYTES: int = 2 * 1024 * 1024  # 2 MB
    _ALLOWED_MIME_TYPES = [
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/gif",
        "image/heic",
        "image/webp",
    ]
    _decoded_base64_image: Optional[bytes] = PrivateAttr(None)

    mime_type: str = Field(
        ..., description="The MIME type of the image (e.g., 'image/jpeg', 'image/png')."
    )
    base64_image: str = Field(
        ..., description="The Base64-encoded string of the image."
    )

    @model_validator(mode="after")
    def validate_mimetype_and_base64(self) -> Self:
        if self.mime_type not in self._ALLOWED_MIME_TYPES:
            allowed_types = ", ".join(self._ALLOWED_MIME_TYPES)
            raise ValueError(f"Invalid MIME type. Allowed types are: {allowed_types}.")

        try:
            decoded_data = b64decode(self.base64_image, validate=True)
        except Exception as e:
            raise ValueError(f"Invalid Base64 string: {str(e)}")

        if len(decoded_data) > self._MAX_SIZE_BYTES:
            raise ValueError(
                f"Base64 data exceeds maximum size of {self._MAX_SIZE_BYTES} bytes."
            )

        self._decoded_base64_image = decoded_data
        return self

    @property
    def decoded_base64(self) -> bytes:
        """Access the decoded Base64 data stored in the private attribute."""
        if self._decoded_base64_image is None:
            raise ValueError(
                "Decoded Base64 data is not available. Ensure validation has passed."
            )
        return self._decoded_base64_image


class ByIdCommand(BaseCommand, ByIdModel):
    """
    Command model for operations targeting a single entity by its unique identifier (`_id`).

    Features:
      - Validates that `_id` is a 24-character string (e.g., MongoDB ObjectId).
      - Provides the `id` property for safe read/write access to the identifier.
      - Useful for commands that must operate on a single entity.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByIdCacheableCommand(BaseCommand, ByIdCacheableModel):
    """
    Cache-aware command model for operations targeting a single entity by its unique identifier (`_id`).

    Extends:
      - All validation and accessor logic from `ByIdCommand`.

    Additional Features:
      - Automatic cache key registration.
      - Embeds the entity ID into cache key patterns (e.g., `SomeCommand:{id}`).
      - Optimized for frequently repeated commands that benefit from cache lookups.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class PaginatedCommand(BaseCommand, PaginatedModel):
    """
    Command model with pagination support.

    Extends:
      - BaseCommand: Provides base command behavior.
      - PaginatedModel: Adds pagination fields (`page_index`, `page_size`) and the `skip` property.

    Usage:
        Suitable for commands that must retrieve or process results in pages.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class PaginatedTokenCommand(BaseCommand, PaginatedTokenModel):
    """
    Command model with stateless pagination support using encrypted tokens.

    Inherits:
      - BaseCommand: Core command behavior.
      - PaginatedTokenModel: Encapsulates encrypted pagination token logic.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByLanguageIdCommand(BaseCommand, ByLanguageIdModel):
    """
    Command model for operations filtered by a language identifier (`language_id`).

    Features:
      - Validates that `language_id` is a 24-character string.
      - Provides safe access via the `language_id` property.
      - Ensures consistency when executing commands in a language-specific context.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByLanguageIdCacheableCommand(BaseCommand, ByLanguageIdCacheableModel):
    """
    Cache-aware command model for operations filtered by a language identifier (`language_id`).

    Extends:
      - All validation and accessor features of `ByLanguageIdCommand`.

    Additional Features:
      - Automatic cache key registration.
      - Cache key patterns include the `language_id` for efficient language-specific caching.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)
