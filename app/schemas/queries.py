from typing import Any
from .base import (
    BaseRequestModel,
    PaginatedModel,
    PaginatedTokenModel,
    CacheableModel,
    ByIdModel,
    ByIdCacheableModel,
    ByLanguageIdModel,
    ByLanguageIdCacheableModel,
)


class BaseQuery(BaseRequestModel):
    """
    Base class for **query models**.

    Use this for DTOs representing **GET request query parameters**.
    Inherits all configuration from `BaseRequestModel`.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByIdQuery(BaseQuery, ByIdModel):
    """
    Query filter for fetching entities by their unique identifier (`_id`).

    Features:
        - Ensures `_id` is a valid 24-character string (commonly used for MongoDB ObjectId).
        - Provides safe access via the `id` property for reading and updating the identifier.
        - Integrates with query patterns that depend on the entity ID, enabling consistent
        filtering across repositories and services.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByIdCacheableQuery(BaseQuery, ByIdCacheableModel):
    """
    Cache-aware query filter for fetching entities by their unique identifier (`_id`).

    Extends:
        - All validation and accessor features of `ByIdQuery`.

    Additional Features:
        - Supports automatic cache key registration.
        - Allows embedding the entity ID into cache key patterns (e.g., `SomeQuery:{id}`).
        - Optimized for scenarios where queries are frequently repeated and benefit
        from cache lookups.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class PaginatedQuery(BaseQuery, PaginatedModel):
    """
    Query model with pagination support.

    Extends:
        BaseQuery: Provides base query-related fields and logic.
        PaginatedModel: Adds standard pagination fields (`page_index`, `page_size`)
        and the computed `skip` property.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class PaginatedTokenQuery(BaseQuery, PaginatedTokenModel, CacheableModel):
    """
    A query model with built-in stateless pagination support.

    Inherits:
        - BaseQuery: Core query model behavior.
        - BasePaginatedToken: Encrypted pagination token handling.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByLanguageIdQuery(BaseQuery, ByLanguageIdModel):
    """
    Query filter base class for fetching entities by their associated `language_id`.

    This class provides:
        - Input validation for `language_id` to ensure correctness and consistency.
        - A standardized query structure for filtering entities by language.
        - Extends the base query to allow safe integration with repository and service layers.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)


class ByLanguageIdCacheableQuery(BaseQuery, ByLanguageIdCacheableModel):
    """
    Cacheable query filter base class for fetching entities by their associated `language_id`.

    This class provides:
        - All functionality of `ByLanguageIdQuery` for filtering by `language_id`.
        - Automatic cache key generation and registration for query results.
        - Cache key patterns may include the `language_id` for efficient entity-specific caching.
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)
