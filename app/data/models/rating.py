from pydantic import Field
from datetime import datetime
from typing import List, Optional, Union

from .base import SoftDeletedEntity, AuditableEntity, EntityBaseModel
from ...core.base import UniqueId
from ...core.utils import datetime_now


class RatingEntityType(SoftDeletedEntity, AuditableEntity):
    """Entity type definitions for rateable entities (USER, PRODUCT, DRIVER, EXPERT, SERVICE, ORDER)."""

    __collection__ = "ratingentitytypes"

    code: str = Field(
        ...,
        description="Unique code identifier (e.g., USER, PRODUCT, DRIVER).",
    )
    display_name: str = Field(..., description="Display name shown in UI.")
    description: Optional[str] = Field(
        default=None,
        description="Detailed description of what this entity type represents.",
    )
    is_active: bool = Field(
        default=True,
        description="Whether this entity type is active and can receive ratings.",
    )

    class Fields(SoftDeletedEntity.Fields, AuditableEntity.F):
        """Database field names for RatingEntityType model."""

        CODE = "Code"
        DISPLAY_NAME = "DisplayName"
        DESCRIPTION = "Description"
        IS_ACTIVE = "IsActive"


class RatingTag(SoftDeletedEntity, AuditableEntity):
    """Rating dimension/sentiment tags scoped to specific entity types (e.g., KNOWLEDGE, PUNCTUALITY)."""

    __collection__ = "ratingtags"

    entity_type_id: UniqueId = Field(
        ..., description="ID of the RatingEntityType this tag is associated with."
    )
    code: str = Field(
        ...,
        description="Unique tag code within entity type (e.g., KNOWLEDGE, PUNCTUALITY, QUALITY).",
    )
    display_name: str = Field(
        ..., description="Display name shown in UI for this rating dimension."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed explanation of what this tag measures."
    )
    is_active: bool = Field(
        default=True,
        description="Whether this tag is active and available for ratings.",
    )
    weight: Optional[int] = Field(
        default=None,
        description="Weight factor for calculating overall rating (1-10 scale).",
    )

    class Fields(SoftDeletedEntity.Fields, AuditableEntity.F):
        ENTITY_TYPE_ID = "EntityTypeId"
        CODE = "Code"
        DISPLAY_NAME = "DisplayName"
        DESCRIPTION = "Description"
        IS_ACTIVE = "IsActive"
        WEIGHT = "Weight"


class RatingContextType(SoftDeletedEntity, AuditableEntity):
    """Context type definitions for rating scenarios (CALL, TRIP, ORDER, CHAT, SESSION, NONE)."""

    __collection__ = "ratingcontexttypes"

    code: str = Field(
        ...,
        description="Unique code identifier (e.g., CALL, TRIP, ORDER, CHAT, SESSION, NONE).",
    )
    display_name: str = Field(
        ..., description="Display name shown in UI for this context."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of when this context applies."
    )
    is_active: bool = Field(
        default=True,
        description="Whether this context type is active and can be used for ratings.",
    )

    class Fields(SoftDeletedEntity.Fields, AuditableEntity.F):
        """Database field names for RatingContextType model."""

        CODE = "Code"
        DISPLAY_NAME = "DisplayName"
        DESCRIPTION = "Description"
        IS_ACTIVE = "IsActive"


class RatingTagScore(EntityBaseModel):
    """Embedded model for individual tag scores within a rating."""

    tag_id: UniqueId = Field(..., description="ID of the RatingTag being scored.")
    score: int = Field(
        ..., ge=1, le=5, description="Score for this specific tag (1-5 stars)."
    )

    class F:
        """Field names for RatingTagScore model."""

        TAG_ID = "TagId"
        SCORE = "Score"


class Rating(SoftDeletedEntity, AuditableEntity):
    """Individual rating record with score, review, tags, and context tracking."""

    __collection__ = "ratings"

    unique_key: UniqueId = Field(
        ...,
        description="Composite unique key format: targetTypeId:targetId:ratedByTypeId:ratedById:contextTypeId:contextId",
    )

    # Target entity (who/what is being rated)
    target_type_id: UniqueId = Field(
        ...,
        description="ID of RatingEntityType defining what kind of entity is being rated.",
    )
    target_id: Union[UniqueId, str] = Field(
        ..., description="Unique identifier of the specific entity being rated."
    )

    # Rater entity (who is giving the rating)
    rated_by_type_id: UniqueId = Field(
        ...,
        description="ID of RatingEntityType defining what kind of entity is rating.",
    )
    rated_by_id: Union[UniqueId, str] = Field(
        ...,
        description="Unique identifier of the entity giving the rating (always required).",
    )

    # Rating context (in what context was the rating given)
    context_type_id: Optional[UniqueId] = Field(
        default=None,
        description="ID of RatingContextType defining the rating scenario. None if rating without context.",
    )
    context_id: Optional[Union[UniqueId, str]] = Field(
        default=None,
        description="Unique identifier of context instance (e.g., specific order/call/trip ID), null for no context.",
    )

    # Rating details
    score: int = Field(..., ge=1, le=5, description="Overall rating score (1-5 stars).")
    has_review: bool = Field(
        default=False, description="Whether a text review is provided with this rating."
    )
    review_text: Optional[str] = Field(
        default=None, description="Optional text review content provided by rater."
    )
    tag_scores: Optional[List[RatingTagScore]] = Field(
        default=None,
        description="List of individual tag scores for multi-dimensional ratings.",
    )
    is_anonymous: bool = Field(
        default=False,
        description="Whether rater's identity should be hidden when displaying this rating.",
    )

    class Fields(SoftDeletedEntity.Fields, AuditableEntity.F):
        """Database field names for Rating model."""

        UNIQUE_KEY = "UniqueKey"
        TARGET_TYPE_ID = "TargetTypeId"
        TARGET_ID = "TargetId"
        RATED_BY_TYPE_ID = "RatedByTypeId"
        RATED_BY_ID = "RatedById"
        CONTEXT_TYPE_ID = "ContextTypeId"
        CONTEXT_ID = "ContextId"
        SCORE = "Score"
        HAS_REVIEW = "HasReview"
        REVIEW_TEXT = "ReviewText"
        TAG_SCORES = "TagScores"
        IS_ANONYMOUS = "IsAnonymous"


class RatingAggregate(SoftDeletedEntity):
    """Pre-calculated rating statistics for efficient summary retrieval."""

    __collection__ = "ratingaggregates"

    target_type_id: UniqueId = Field(
        ..., description="ID of RatingEntityType for the entity being aggregated."
    )
    target_id: Union[UniqueId, str] = Field(
        ..., description="Unique identifier of the entity these stats belong to."
    )

    # Aggregate statistics
    rating_count: int = Field(
        default=0, ge=0, description="Total number of ratings received by this entity."
    )
    rating_sum: int = Field(
        default=0,
        ge=0,
        description="Sum of all rating scores (for average calculation).",
    )
    last_rated_at: Optional[datetime] = Field(
        default=None, description="Timestamp of the most recently added rating."
    )
    created_at: datetime = Field(
        default_factory=datetime_now,
        description="When this aggregate record was first created.",
    )

    @property
    def average_rating(self) -> float:
        """Computed average rating from rating_sum and rating_count."""
        if self.rating_count > 0:
            return round(self.rating_sum / self.rating_count, 2)
        return 0.0

    class Fields(SoftDeletedEntity.Fields):
        """Database field names for RatingAggregate model."""

        TARGET_TYPE_ID = "TargetTypeId"
        TARGET_ID = "TargetId"
        RATING_COUNT = "RatingCount"
        RATING_SUM = "RatingSum"
        LAST_RATED_AT = "LastRatedAt"
        CREATED_AT = "CreatedAt"


class RatingTagAggregate(SoftDeletedEntity):
    """Pre-calculated statistics for individual tag scores across all ratings."""

    __collection__ = "ratingtagaggregates"

    target_type_id: UniqueId = Field(
        ..., description="ID of RatingEntityType for the entity being aggregated."
    )
    target_id: Union[UniqueId, str] = Field(
        ..., description="Unique identifier of the entity these tag stats belong to."
    )
    tag_id: UniqueId = Field(..., description="ID of the RatingTag being aggregated.")

    # Tag-specific aggregate statistics
    rating_count: int = Field(
        default=0,
        ge=0,
        description="Number of ratings that included this specific tag.",
    )
    rating_sum: int = Field(
        default=0, ge=0, description="Sum of scores for this tag across all ratings."
    )
    last_rated_at: Optional[datetime] = Field(
        default=None, description="When this tag was last scored in a rating."
    )
    created_at: datetime = Field(
        default_factory=datetime_now,
        description="When this tag aggregate record was first created.",
    )

    @property
    def average_rating(self) -> float:
        """Computed average score for this tag from rating_sum and rating_count."""
        if self.rating_count > 0:
            return round(self.rating_sum / self.rating_count, 2)
        return 0.0

    class Fields(SoftDeletedEntity.Fields):
        """Database field names for RatingTagAggregate model."""

        TARGET_TYPE_ID = "TargetTypeId"
        TARGET_ID = "TargetId"
        TAG_ID = "TagId"
        RATING_COUNT = "RatingCount"
        RATING_SUM = "RatingSum"
        LAST_RATED_AT = "LastRatedAt"
        CREATED_AT = "CreatedAt"
