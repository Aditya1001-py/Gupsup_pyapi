from abc import ABC, abstractmethod
import asyncio
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from ..data.repository import Repository
from ..data.models.locker import Locker


LOCK_KEY_PREFIXES = {
    "signup": "signup:{}:{}",
    "phone": "phone:{}",
    "email": "email:{}",
    "subscription": "subscription:{}",
    "enrollment": "enrollment:{}",
    "payment": "payment:{}",
    "order": "order:{}",
}


class ILockerService(ABC):
    @abstractmethod
    async def get_lock(self, key: str) -> Optional[Locker]:
        pass

    @abstractmethod
    async def remove_lock(self, key: str | List[str]) -> None:
        pass

    @abstractmethod
    async def set_lock(self, key: str, expired_at: datetime) -> str:
        pass

    @abstractmethod
    async def wait_till_timeout(self, locker: Locker) -> None:
        pass

    @abstractmethod
    async def acquire(self, key: str, expire_secs: int = 30) -> "LockWrapper":
        pass

    @abstractmethod
    async def acquire_multiple(
        self, keys: List[str], expire_secs: int = 30
    ) -> "LockWrapper":
        pass


class LockWrapper:
    def __init__(self, keys: str | List[str], service: ILockerService):
        self.keys = [keys] if isinstance(keys, str) else keys
        self.service = service

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.service.remove_lock(self.keys)


class LockerService(ILockerService):
    """
    Service to manage distributed locking using Locker entities.

    This service provides methods to acquire, release, and wait for locks. Locks are identified by unique keys and
    have an expiration time to ensure no indefinite blocking occurs.

    Attributes:
      locker_repo (Repository[Locker]): Repository instance for interacting with the locker collection.
    """

    def __init__(self, locker_repo: Repository[Locker]) -> None:
        """
        Initializes the LockerService with the required repository.

        Args:
          locker_repo (Repository[Locker]): The repository for managing `Locker` entities.
        """
        self._locker_repo = locker_repo

    async def get_lock(self, key: str) -> Optional[Locker]:
        """
        Retrieves a lock based on the given key.

        Args:
          key (str): The unique identifier for the lock.

        Returns:
          Optional[Locker]: The `Locker` entity if it exists; otherwise, `None`.
        """
        _entity = await self._locker_repo.get_async_collection().find_one(
            {Locker.Fields.KEY: key}
        )
        return self._locker_repo.to_entity(_entity)

    async def remove_lock(self, key: str | List[str]) -> None:
        """
        Removes an existing lock by key.

        Args:
          key (str): The unique identifier for the lock to remove.
        """
        keys = [key] if isinstance(key, str) else key
        await self._locker_repo.delete_all_async(
            {Locker.Fields.KEY: {"$in": keys}}, True
        )

    async def set_lock(self, key: str, expired_at: datetime) -> str:
        """
        Creates or updates a lock with a specified expiration time.

        Args:
          key (str): The unique identifier for the lock.
          expired_at (datetime): The UTC timestamp when the lock should expire.

        Returns:
          str: The unique identifier for the created lock.
        """
        await self.remove_lock(key)
        lock_id = await self._locker_repo.insert_async(
            Locker(key=key, expired_at=expired_at)
        )
        return lock_id

    async def wait_till_timeout(self, locker: Locker) -> None:
        """
        Waits until the specified lock's expiration time.

        Args:
          locker (Locker): The lock entity containing the expiration timestamp.
        """
        datetime_now = datetime.now(timezone.utc)
        if locker.expired_at > datetime_now:
            wait_time = locker.expired_at - datetime_now
            if wait_time.total_seconds() > 0:
                await asyncio.sleep(wait_time.total_seconds())
        await self.remove_lock(locker.key)

    async def acquire(self, key: str, expire_secs: int = 30) -> LockWrapper:
        """
        Acquires a lock with a specified expiration time. If the lock already exists,
        waits until it expires before acquiring it.

        Args:
          key (str): The unique identifier for the lock.
          expire_secs (int): The number of seconds until the lock expires. Defaults to 30 seconds.

        Returns:
          str: The unique identifier of the newly acquired lock.
        """
        locker = await self.get_lock(key)
        expired_at = datetime.now(timezone.utc) + timedelta(seconds=expire_secs)
        if locker:
            await self.wait_till_timeout(locker)
        await self.set_lock(key, expired_at)
        return LockWrapper(key, self)

    async def acquire_multiple(
        self, keys: List[str], expire_secs: int = 30
    ) -> LockWrapper:
        """
        Acquires locks for a list of keys. This function will check if any existing locks
        are present for the provided keys, determine the maximum expiration time,
        wait until that time, and then set new expiration times for all locks.

        Args:
          keys (List[str]): A list of keys for which the locks are to be acquired.
          expire_secs (int, optional): The expiration time for each lock in seconds. Defaults to 30 seconds.

        Returns:
          str: A concatenated string of the generated lock IDs.

        Raises:
          Exception: Raises an exception if there is an error during the lock acquisition process.
        """
        lockers = await self._locker_repo.get_all_async(
            func=lambda x: {**x, Locker.Fields.KEY: {"$in": keys}},
            include_deleted=False,
        )
        if lockers:
            max_expire = max([lc.expired_at for lc in lockers])
            datetime_now = datetime.now(timezone.utc)
            if max_expire > datetime_now:
                wait_time = max_expire - datetime_now
                if wait_time.total_seconds() > 0:
                    await asyncio.sleep(wait_time.total_seconds())
            await self.remove_lock(keys)

        expired_at = datetime.now(timezone.utc) + timedelta(seconds=expire_secs)
        lockers = [Locker(key=k, expired_at=expired_at) for k in keys]
        await self._locker_repo.insert_bulk_async(lockers)
        return LockWrapper(keys, self)
