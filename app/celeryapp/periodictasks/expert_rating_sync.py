from datetime import datetime
from typing import List, Optional
from celery.schedules import crontab
from pymongo import UpdateOne
from logging import getLogger
from ..base import BaseTask
from ...core.base import UniqueId
from ...core.constants import EXPERT_RATING_TARGET_TYPE_ID
from ...core.utils import datetime_now, parse_datetime
from ...data.repository import Repository
from ...data.models.expert import Expert
from ...data.models.setting import Setting
from ...data.models.rating import RatingAggregate
from ...schemas.context import UserContext
from ...container import resolve

_LOGGER = getLogger(__name__)


class ExpertRatingSyncTask(BaseTask):
    """
    Periodic task to sync expert ratings from RatingAggregate to Expert collection.

    Runs every hour to ensure expert ratings are up-to-date.
    Uses Setting.Keys.EXPERT_RATING_SYNCED_AT to track last sync timestamp.
    """

    __periodic__ = {"schedule": crontab(minute="0")}  # Every hour at minute 0
    name = "expert_rating_sync_task"
    max_retries = 3
    default_retry_delay = 300  # 5 minutes

    async def run_async(self):  # type: ignore
        """
        Sync expert ratings from RatingAggregate collection to Expert collection.

        Process:
        1. Get last sync timestamp from settings
        2. Query RatingAggregate for experts updated since last sync
        3. Batch update Expert collection with rating data
        4. Update last sync timestamp in settings
        """
        try:
            now = datetime_now()
            user_ctx = UserContext.bgtask_context()
            setting_repo = resolve(Repository[Setting], self.container)
            expert_repo = resolve(Repository[Expert], self.container)
            rating_aggr_repo = resolve(Repository[RatingAggregate], self.container)

            setting_entity = await setting_repo.find_one_async(
                {
                    Setting.F.IS_ACTIVE: True,
                    Setting.F.KEY: Setting.Keys.EXPERT_RATING_SYNCED_AT,
                },
                include_deleted=False,
            )
            last_sync_at: Optional[datetime] = (
                parse_datetime(setting_entity.value)
                if setting_entity and setting_entity.value
                else None
            )

            query = {
                RatingAggregate.F.DELETED: False,
                RatingAggregate.F.TARGET_TYPE_ID: UniqueId(
                    EXPERT_RATING_TARGET_TYPE_ID
                ),
                RatingAggregate.F.LAST_RATED_AT: {"$gt": last_sync_at, "$ne": None},
            }

            total_synced = 0
            next_cursor: Optional[UniqueId] = None
            expert_coll = expert_repo.get_async_collection()
            rating_aggregate_coll = rating_aggr_repo.get_async_collection()
            while True:
                _query = query.copy()
                if next_cursor:
                    _query[RatingAggregate.F.ID] = {"$gt": next_cursor}

                cursor = (
                    rating_aggregate_coll.find(_query)
                    .sort(RatingAggregate.F.ID, 1)
                    .limit(1000)
                )
                operations: List[UpdateOne] = []
                async for doc in cursor:
                    if not (entity := rating_aggr_repo.to_entity(doc)):
                        continue

                    expert_id = UniqueId(entity.target_id)
                    operations.append(
                        UpdateOne(
                            {Expert.F.ID: expert_id},
                            {
                                "$set": {
                                    Expert.F.AVERAGE_RATING: entity.average_rating,
                                    Expert.F.RATING_COUNT: entity.rating_count,
                                    Expert.F.UPDATED_AT: now,
                                    Expert.F.UPDATED_BY: user_ctx.id,
                                }
                            },
                        )
                    )
                    next_cursor = entity.id
                    total_synced += 1

                if not operations:
                    break

                await expert_coll.bulk_write(operations)

            if not setting_entity:
                setting_entity = Setting(
                    _id=UniqueId(),
                    key=Setting.Keys.EXPERT_RATING_SYNCED_AT,
                    value=now.isoformat(),
                    created_by=user_ctx.id,
                )
                await setting_repo.insert_async(setting_entity)
                _LOGGER.info("Created new EXPERT_RATING_SYNCED_AT setting")
                _LOGGER.info(
                    "Expert rating sync completed successfully. Total: %d | Started at: %s",
                    total_synced,
                    now.isoformat(),
                )
                return

            setting_entity.value = now.isoformat()
            setting_entity.updated_at = now
            setting_entity.updated_by = user_ctx.id
            await setting_repo.update_async(setting_entity)
            _LOGGER.info(
                "Expert rating sync completed successfully. Total: %d | Started at: %s",
                total_synced,
                now.isoformat(),
            )

        except Exception as exc:
            _LOGGER.exception("Error during expert rating sync task")
            raise exc
