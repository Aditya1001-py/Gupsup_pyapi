from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Union
from logging import getLogger
from pymongo import UpdateOne
from ..core.base import UniqueId
from ..core.utils import datetime_now
from ..core.cache import ICacheStore, CacheKey
from ..data.models.rating import (
    Rating,
    RatingEntityType,
    RatingContextType,
    RatingTag,
    RatingAggregate,
    RatingTagAggregate,
    RatingTagScore,
)
from ..data.repository import Repository
from ..schemas.context import UserContext
from ..data.models.rating import RatingAggregate, RatingTagAggregate

_LOGGER = getLogger(__name__)


class RatingError(Exception):
    """
    Exception raised for rating service errors.

    Supports a single error message or a list of messages for detailed reporting.

    Attributes:
        messages (list[str]): List of error messages.
        details (Optional[Dict[str, Any]]): Additional error details.
    """

    def __init__(
        self,
        message: Union[str, List[str]] = "Rating service error",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Initialize the RatingError instance.

        Args:
            message (Union[str, List[str]]): Error message or list of messages.
            details (Optional[Dict[str, Any]]): Additional error context.
        """
        # Normalize message to a list
        self.messages = [message] if isinstance(message, str) else list(message)
        self.details = details or {}
        super().__init__(", ".join(self.messages))

    def __str__(self) -> str:
        """
        Return a human-readable string representation of the error.
        """
        error_str = "; ".join(self.messages)
        if self.details:
            return f"{error_str} | Details: {self.details}"
        return error_str


class IRatingService(ABC):
    """Abstract interface for rating service operations."""

    @abstractmethod
    async def create_rating(
        self,
        target_type_id: UniqueId,
        target_id: Union[UniqueId, str],
        rated_by_type_id: UniqueId,
        rated_by_id: Union[UniqueId, str],
        score: int,
        context_type_id: Optional[UniqueId] = None,
        context_id: Optional[Union[UniqueId, str]] = None,
        review_text: Optional[str] = None,
        tag_scores: Optional[List[RatingTagScore]] = None,
        is_anonymous: bool = False,
        created_by: Optional[UniqueId] = None,
    ) -> Rating:
        """
        Create a new rating with optional review and tag scores.

        Args:
            target_type_id: ID of RatingEntityType being rated
            target_id: Unique identifier of target entity
            rated_by_type_id: ID of RatingEntityType giving rating
            rated_by_id: Unique identifier of rater entity
            score: Overall rating score (1-5)
            context_type_id: Optional ID of RatingContextType (None if no context)
            context_id: Optional context instance identifier
            review_text: Optional text review
            tag_scores: Optional list of individual tag scores
            is_anonymous: Whether to hide rater identity
            created_by: Optional creator ID (defaults to user from context)

        Returns:
            Rating: The created rating entity

        Raises:
            RatingError: If validation fails, duplicate exists, or database operation fails
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_bulk_aggregates(
        self,
        target_type_id: UniqueId,
        target_ids: List[Union[UniqueId, str]],
        include_tag_aggregates: bool = False,
        bypass_cache: bool = False,
        include_deleted: bool = False,
    ) -> Dict[str, RatingAggregate]:
        """
        Get rating aggregates for multiple entities of the same type.

        Uses MongoDB aggregation pipeline for optimal performance.

        Args:
            target_type_id: ID of RatingEntityType
            target_ids: List of target entity identifiers
            include_tag_aggregates: Whether to include tag aggregates for each entity
            bypass_cache: Whether to bypass cache and fetch fresh data from database
            include_deleted: Whether to include soft-deleted aggregates

        Returns:
            Dict[str, RatingAggregateResult]: Dictionary mapping target_id to aggregate results

        Raises:
            RatingError: If target_ids is empty, invalid, or database operation fails
        """
        raise NotImplementedError()

    @abstractmethod
    def generate_unique_key(
        self,
        target_type_id: UniqueId,
        target_id: Union[UniqueId, str],
        rated_by_type_id: UniqueId,
        rated_by_id: Union[UniqueId, str],
        context_type_id: Optional[UniqueId] = None,
        context_id: Optional[Union[UniqueId, str]] = None,
    ) -> str:
        """
        Generate composite unique key for rating.

        Args:
            target_type_id: ID of RatingEntityType being rated
            target_id: Unique identifier of target entity
            rated_by_type_id: ID of RatingEntityType giving rating
            rated_by_id: Unique identifier of rater entity
            context_type_id: Optional ID of RatingContextType
            context_id: Optional context instance identifier

        Returns:
            str: Formatted unique key
        """
        raise NotImplementedError()


class RatingService(IRatingService):
    """Concrete implementation of rating service operations."""

    def __init__(
        self,
        user_ctx: UserContext,
        cache_store: ICacheStore,
        rating_repo: Repository[Rating],
        rating_entity_type_repo: Repository[RatingEntityType],
        rating_context_type_repo: Repository[RatingContextType],
        rating_tag_repo: Repository[RatingTag],
        rating_aggregate_repo: Repository[RatingAggregate],
        rating_tag_aggregate_repo: Repository[RatingTagAggregate],
    ):
        """
        Initialize rating service with required dependencies.

        Args:
            user_ctx: User context containing authenticated user information
            rating_repo: Repository for rating entities
            rating_entity_type_repo: Repository for rating entity types
            rating_context_type_repo: Repository for rating context types
            rating_tag_repo: Repository for rating tags
            rating_aggregate_repo: Repository for rating aggregates
            rating_tag_aggregate_repo: Repository for rating tag aggregates
        """
        self._user_ctx = user_ctx
        self._cache_store = cache_store
        self._rating_repo = rating_repo
        self._rating_entity_type_repo = rating_entity_type_repo
        self._rating_context_type_repo = rating_context_type_repo
        self._rating_tag_repo = rating_tag_repo
        self._rating_aggregate_repo = rating_aggregate_repo
        self._rating_tag_aggregate_repo = rating_tag_aggregate_repo

    async def __remove_cache_by_target_type(self, target_type_id: UniqueId) -> None:
        """Remove cache entries related to a specific target type ID."""
        cache_key = self._cache_store.prepare_key(
            CacheKey(
                key=f"{RatingAggregate.__name__}:type:{{0}}:byids:",
                prefixes=[
                    f"{RatingAggregate.__name__}:type:{{0}}",
                    f"{RatingAggregate.__name__}:type:{{0}}:byids:",
                ],
            ),
            str(target_type_id),
        )

        await self._cache_store.remove(cache_key)
        await self._cache_store.remove_by_prefixes_async(cache_key.prefixes)

    # region Rating Management

    async def create_rating(
        self,
        target_type_id: UniqueId,
        target_id: Union[UniqueId, str],
        rated_by_type_id: UniqueId,
        rated_by_id: Union[UniqueId, str],
        score: int,
        context_type_id: Optional[UniqueId] = None,
        context_id: Optional[Union[UniqueId, str]] = None,
        review_text: Optional[str] = None,
        tag_scores: Optional[List[RatingTagScore]] = None,
        is_anonymous: bool = False,
        created_by: Optional[UniqueId] = None,
    ) -> Rating:
        """Create a new rating with optional review and tag scores."""

        try:
            if not 1 <= score <= 5:
                raise RatingError(
                    "Rating score must be between 1 and 5",
                    details={"score": score, "valid_range": "1-5"},
                )
            if not target_type_id or not target_id:
                raise RatingError(
                    "Target entity information is required",
                    details={"target_type_id": target_type_id, "target_id": target_id},
                )
            if not rated_by_type_id or not rated_by_id:
                raise RatingError(
                    "Rater entity information is required",
                    details={
                        "rated_by_type_id": rated_by_type_id,
                        "rated_by_id": rated_by_id,
                    },
                )

            # Validate entity types exist and are active
            cursor = self._rating_entity_type_repo.get_async_collection().find(
                {
                    RatingEntityType.F.IS_ACTIVE: True,
                    RatingEntityType.F.DELETED: False,
                    RatingEntityType.F.ID: {
                        "$in": list({target_type_id, rated_by_type_id})
                    },
                },
                {RatingEntityType.F.ID: 1},
            )
            found_type_ids = {
                e.get(RatingEntityType.F.ID) for e in await cursor.to_list(length=2)
            }
            if target_type_id not in found_type_ids:
                raise RatingError(
                    f"Target entity type '{target_type_id}' not found or inactive",
                    details={"target_type_id": target_type_id},
                )
            if rated_by_type_id not in found_type_ids:
                raise RatingError(
                    f"Rater entity type '{rated_by_type_id}' not found or inactive",
                    details={"rated_by_type_id": rated_by_type_id},
                )

            # Prevent self-rating when both entities are of the same type
            if target_type_id == rated_by_type_id and target_id == rated_by_id:
                raise RatingError(
                    "Self-rating is not allowed",
                    details={
                        "target_type_id": target_type_id,
                        "target_id": target_id,
                        "rated_by_type_id": rated_by_type_id,
                        "rated_by_id": rated_by_id,
                    },
                )

            if tag_scores:
                tag_scores = list({ts.tag_id: ts for ts in tag_scores}.values())
                if any(ts.score < 1 or ts.score > 5 for ts in tag_scores):
                    raise RatingError(
                        "Invalid tag scores found. All tag scores must be between 1 and 5"
                    )

                cursor = self._rating_tag_repo.get_async_collection().find(
                    {
                        RatingTag.F.DELETED: False,
                        RatingTag.F.IS_ACTIVE: True,
                        RatingTag.F.ENTITY_TYPE_ID: target_type_id,
                        RatingTag.F.ID: {"$in": [ts.tag_id for ts in tag_scores]},
                    },
                    {RatingTag.F.ID: 1},
                )
                valid_tag_ids = {
                    t.get(RatingTag.F.ID)
                    for t in await cursor.to_list(length=None)
                    if t and isinstance(t, dict)
                }
                tag_scores = [t for t in tag_scores if t.tag_id in valid_tag_ids]

            # Validate context consistency: both or neither must be provided
            if (context_type_id is None) != (context_id is None):
                raise RatingError(
                    "Both context_type_id and context_id must be provided together or both must be None",
                    details={
                        "context_type_id": context_type_id,
                        "context_id": context_id,
                    },
                )

            if context_type_id:
                context_type = await self._rating_context_type_repo.get_async_collection().find_one(
                    {
                        RatingContextType.F.ID: context_type_id,
                        RatingContextType.F.IS_ACTIVE: True,
                        RatingContextType.F.DELETED: False,
                    },
                    {RatingContextType.F.ID: 1},
                )
                if not context_type:
                    raise RatingError(
                        f"Rating context type '{context_type_id}' not found or inactive",
                        details={"context_type_id": context_type_id},
                    )

            unique_key = self.generate_unique_key(
                target_type_id=target_type_id,
                target_id=target_id,
                rated_by_type_id=rated_by_type_id,
                rated_by_id=rated_by_id,
                context_type_id=context_type_id,
                context_id=context_id,
            )

            existing = await self._rating_repo.get_async_collection().find_one(
                {Rating.F.UNIQUE_KEY: unique_key, Rating.F.DELETED: False},
                {Rating.F.ID: 1},
            )
            if existing:
                raise RatingError(
                    "Rating already exists with this unique key. Use update instead.",
                    details={
                        "unique_key": unique_key,
                        "existing_rating_id": str(existing.get(Rating.F.ID)),
                    },
                )

            # Create rating entity
            now = datetime_now()
            creator_id = created_by or self._user_ctx.id
            rating = Rating(
                _id=UniqueId(),
                unique_key=unique_key,
                target_type_id=target_type_id,
                target_id=target_id,
                rated_by_type_id=rated_by_type_id,
                rated_by_id=rated_by_id,
                context_type_id=context_type_id,
                context_id=context_id,
                score=score,
                has_review=bool(review_text),
                review_text=review_text,
                tag_scores=tag_scores if tag_scores else None,
                is_anonymous=is_anonymous,
                created_by=creator_id,
            )
            await self._rating_repo.insert_async(rating)
            _LOGGER.debug(f"Created new rating: {rating.id}")

            aggregate_collection = self._rating_aggregate_repo.get_async_collection()

            try:
                await aggregate_collection.update_one(
                    {
                        RatingAggregate.F.DELETED: False,
                        RatingAggregate.F.TARGET_ID: target_id,
                        RatingAggregate.F.TARGET_TYPE_ID: target_type_id,
                    },
                    {
                        "$inc": {
                            RatingAggregate.F.RATING_COUNT: 1,
                            RatingAggregate.F.RATING_SUM: score,
                        },
                        "$set": {RatingAggregate.F.LAST_RATED_AT: now},
                        "$setOnInsert": {
                            RatingAggregate.F.ID: UniqueId(),
                            RatingAggregate.F.TARGET_ID: target_id,
                            RatingAggregate.F.TARGET_TYPE_ID: target_type_id,
                            RatingAggregate.F.CREATED_AT: now,
                            RatingAggregate.F.DELETED: False,
                        },
                    },
                    upsert=True,
                )
            except Exception as ex:
                _LOGGER.exception(
                    "Failed to update rating aggregate, rolling back rating creation"
                )
                await self._rating_repo.delete_by_id_async(rating.id, True)
                raise RatingError(
                    "Failed to update rating aggregate. Rating creation rolled back.",
                    details={"error": str(ex), "rating_id": str(rating.id)},
                )

            tag_aggregate_operations = [
                UpdateOne(
                    {
                        RatingTagAggregate.F.DELETED: False,
                        RatingTagAggregate.F.TARGET_ID: target_id,
                        RatingTagAggregate.F.TARGET_TYPE_ID: target_type_id,
                        RatingTagAggregate.F.TAG_ID: tag_score.tag_id,
                    },
                    {
                        "$inc": {
                            RatingTagAggregate.F.RATING_COUNT: 1,
                            RatingTagAggregate.F.RATING_SUM: tag_score.score,
                        },
                        "$set": {RatingTagAggregate.F.LAST_RATED_AT: now},
                        "$setOnInsert": {
                            RatingTagAggregate.F.ID: UniqueId(),
                            RatingTagAggregate.F.TARGET_ID: target_id,
                            RatingTagAggregate.F.TARGET_TYPE_ID: target_type_id,
                            RatingTagAggregate.F.TAG_ID: tag_score.tag_id,
                            RatingTagAggregate.F.CREATED_AT: now,
                            RatingTagAggregate.F.DELETED: False,
                        },
                    },
                    upsert=True,
                )
                for tag_score in (tag_scores or [])
            ]
            if tag_aggregate_operations:
                try:
                    await self._rating_tag_aggregate_repo.get_async_collection().bulk_write(
                        tag_aggregate_operations
                    )
                except Exception as ex:
                    _LOGGER.exception(
                        "Failed to update tag aggregates, rolling back rating creation"
                    )

                    try:
                        await aggregate_collection.update_one(
                            {
                                RatingAggregate.F.DELETED: False,
                                RatingAggregate.F.TARGET_ID: target_id,
                                RatingAggregate.F.TARGET_TYPE_ID: target_type_id,
                            },
                            {
                                "$inc": {
                                    RatingAggregate.F.RATING_COUNT: -1,
                                    RatingAggregate.F.RATING_SUM: -score,
                                }
                            },
                        )
                    except Exception:
                        _LOGGER.exception(
                            "Failed to rollback rating aggregate after tag aggregate failure"
                        )

                    await self._rating_repo.delete_by_id_async(rating.id, True)
                    raise RatingError(
                        "Failed to update rating tag aggregates. Rating creation rolled back.",
                        details={
                            "error": str(ex),
                            "rating_id": str(rating.id),
                        },
                    )

            _LOGGER.info(f"Rating created successfully: {rating.id}")
            await self.__remove_cache_by_target_type(target_type_id)
            return rating

        except RatingError:
            raise

        except Exception as exc:
            _LOGGER.exception("Unexpected error during rating creation")
            raise RatingError(
                "An unexpected error occurred during rating creation",
                details={"error": str(exc)},
            )

    # endregion

    # region Aggregates Management

    async def get_bulk_aggregates(
        self,
        target_type_id: UniqueId,
        target_ids: List[Union[UniqueId, str]],
        include_tag_aggregates: bool = False,
        bypass_cache: bool = False,
        include_deleted: bool = False,
    ) -> Dict[str, RatingAggregate]:
        """Get rating aggregates for multiple entities using optimized pipeline."""

        if not target_ids:
            raise RatingError(
                "Target IDs list cannot be empty",
                details={"target_ids_count": 0},
            )
        if not target_type_id:
            raise RatingError(
                "Target type ID is required",
                details={"target_type_id": target_type_id},
            )

        try:

            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{RatingAggregate.__name__}:type:{{0}}:byids:{{1}}",
                    prefixes=[
                        f"{RatingAggregate.__name__}:type:{{0}}",
                        f"{RatingAggregate.__name__}:type:{{0}}:byids:",
                    ],
                ),
                str(target_type_id),
                ",".join([str(tid) for tid in target_ids]),
            )

            if not bypass_cache:
                if response := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for bulk aggregates: %s", cache_key)
                    return response

            _LOGGER.debug("Cache miss for bulk aggregates: %s", cache_key)

            match_filter = {
                RatingAggregate.F.TARGET_TYPE_ID: target_type_id,
                RatingAggregate.F.TARGET_ID: {"$in": target_ids},
            }
            entity_type_match = {
                RatingEntityType.F.IS_ACTIVE: True,
            }

            if not include_deleted:
                match_filter[RatingAggregate.F.DELETED] = False
                entity_type_match[RatingEntityType.F.DELETED] = False

            pipeline = [
                {"$match": match_filter},
                {
                    "$lookup": {
                        "from": RatingEntityType.__collection__,
                        "localField": RatingAggregate.F.TARGET_TYPE_ID,
                        "foreignField": RatingEntityType.F.ID,
                        "pipeline": [
                            {"$match": entity_type_match},
                            {"$project": {RatingEntityType.F.ID: 1}},
                        ],
                        "as": "TargetType",
                    }
                },
                {"$unwind": "$TargetType"},
            ]
            cursor = self._rating_aggregate_repo.get_async_collection().aggregate(
                pipeline
            )
            response: Dict[str, RatingAggregate] = {}
            async for doc in cursor:
                if not isinstance(doc, dict):
                    continue

                aggregate = self._rating_aggregate_repo.to_entity(doc)
                if not aggregate:
                    continue

                response[str(aggregate.target_id)] = RatingAggregate(
                    target_id=aggregate.target_id,
                    aggregate=aggregate,
                )

            if include_tag_aggregates:
                target_ids = list(response.keys())
                match_filter = {
                    RatingTagAggregate.F.TARGET_TYPE_ID: target_type_id,
                    RatingTagAggregate.F.TARGET_ID: {"$in": target_ids},
                }

                tag_match = {RatingTag.F.IS_ACTIVE: True}
                if not include_deleted:
                    match_filter[RatingTagAggregate.F.DELETED] = False
                    tag_match[RatingTag.F.DELETED] = False

                pipeline = [
                    {"$match": match_filter},
                    {
                        "$lookup": {
                            "from": RatingTag.__collection__,
                            "localField": RatingTagAggregate.F.TAG_ID,
                            "foreignField": RatingTag.F.ID,
                            "pipeline": [{"$match": tag_match}],
                            "as": "Tag",
                        }
                    },
                    {"$unwind": "$Tag"},
                ]
                cursor = (
                    self._rating_tag_aggregate_repo.get_async_collection().aggregate(
                        pipeline
                    )
                )
                target_tags: Dict[str, List[RatingTagAggregate]] = {}
                async for doc in cursor:
                    if not isinstance(doc, dict):
                        continue

                    tag = self._rating_tag_repo.to_entity(doc.get("Tag"))
                    if not tag:
                        continue

                    tag_aggregate = self._rating_tag_aggregate_repo.to_entity(doc)
                    if not tag_aggregate:
                        continue

                    target_id = str(tag_aggregate.target_id)
                    target_tags.setdefault(target_id, [])
                    target_tags[target_id].append(
                        RatingTagAggregate(
                            tag=tag,
                            aggregate=tag_aggregate,
                        )
                    )

                for target_id, tag_aggregates in target_tags.items():
                    if target_id in response:
                        response[target_id].tag_aggregates = tag_aggregates

            await self._cache_store.set_async(cache_key, response)
            return response

        except RatingError:
            raise

        except Exception as e:
            _LOGGER.error(f"Failed to fetch bulk aggregates: {str(e)}")
            raise RatingError(
                "Failed to fetch bulk aggregates from database",
                details={
                    "target_type_id": str(target_type_id),
                    "target_ids_count": len(target_ids),
                    "error": str(e),
                },
            )

    # endregion

    # region Utility Methods

    def generate_unique_key(
        self,
        target_type_id: UniqueId,
        target_id: Union[UniqueId, str],
        rated_by_type_id: UniqueId,
        rated_by_id: Union[UniqueId, str],
        context_type_id: Optional[UniqueId] = None,
        context_id: Optional[Union[UniqueId, str]] = None,
    ) -> str:
        """Generate composite unique key for rating."""
        key = f"{target_type_id}:{target_id}:{rated_by_type_id}:{rated_by_id}"
        if context_type_id is None or context_id is None:
            return key

        key += f":{context_type_id}:{context_id}"
        return key

    # endregion
