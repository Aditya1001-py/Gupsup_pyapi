from datetime import datetime, timezone
from typing import Optional, Tuple, cast
from celery.schedules import crontab
from pymongo import DeleteOne
from ..tasks.base import BaseTask
from ...data.repository import Repository
from ...data.models.locker import Locker


class LockerCleanupTask(BaseTask):
    __periodic__ = {"schedule": crontab(hour="1")}
    name = "locker_cleanup_task"
    max_retries = 3
    default_retry_delay = 10

    async def run_async(self): # type: ignore
        locker_repo = cast(Repository[Locker], self.resolve(Repository[Locker]))
        locker_coll = locker_repo.get_async_collection()
        last_entry: Optional[Tuple[datetime, str]] = None
        dtnow = datetime.now(timezone.utc)
        while True:
            query: dict = {Locker.Fields.EXPIRED_AT: {"$lt": dtnow}}
            if last_entry:
                last_created, last_id = last_entry
                query["$or"] = [
                    {Locker.Fields.CREATED_AT: {"$lt": last_created}},
                    {
                        Locker.Fields.CREATED_AT: last_created,
                        Locker.Fields.ID: {"$lt": last_id},
                    },
                ]
            cursor = locker_coll.find(query).limit(500)
            entities = await locker_repo.to_entities_async(cursor)
            if not entities:
                break

            deletes = [DeleteOne({Locker.Fields.ID: entity.id}) for entity in entities]
            await locker_coll.bulk_write(deletes)
            last_entry = (entities[-1].created_at, entities[-1].id)  # type: ignore
