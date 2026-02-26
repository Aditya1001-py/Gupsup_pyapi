from abc import ABC, abstractmethod
import asyncio
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from ..data.repository import Repository
from ..data.models.locker import Locker


LOCK_KEY_PREFIXES = {
    """
    Predefined lock key prefixes for different business operations.
    
    Used to create consistent, namespaced lock keys for various system operations.
    Format strings support string formatting with .format() method.
    
    Available prefixes:
        - signup: For user registration operations (expects 2 parameters)
        - phone: For phone number operations (expects 1 parameter)  
        - email: For email operations (expects 1 parameter)
        - subscription: For subscription operations (expects 1 parameter)
        - enrollment: For enrollment operations (expects 1 parameter)
        - payment: For payment processing operations (expects 1 parameter)
        - order: For order processing operations (expects 1 parameter)
    """
    "signup": "signup:{}:{}",
    "phone": "phone:{}",
    "email": "email:{}",
    "subscription": "subscription:{}",
    "enrollment": "enrollment:{}",
    "payment": "payment:{}",
    "order": "order:{}",
}


class ILockerService(ABC):
    """
    Abstract interface for distributed locking service operations.

    Provides methods to manage locks with expiration times to prevent indefinite blocking.
    Supports both single and multiple key locking with automatic cleanup.
    """

    @abstractmethod
    async def get_lock(self, key: str) -> Optional[Locker]:
        """
        Retrieves an existing lock by its unique key.

        Args:
            key (str): The unique identifier for the lock.

        Returns:
            Optional[Locker]: The lock entity if it exists, None otherwise.
        """
        pass

    @abstractmethod
    async def remove_lock(self, key: str | List[str]) -> None:
        """
        Removes one or more locks by their keys.

        Args:
            key (str | List[str]): Single key string or list of keys to remove.
        """
        pass

    @abstractmethod
    async def set_lock(self, key: str, expired_at: datetime) -> str:
        """
        Creates or updates a lock with specified expiration time.

        Args:
            key (str): The unique identifier for the lock.
            expired_at (datetime): UTC timestamp when the lock should expire.

        Returns:
            str: The unique identifier of the created lock.
        """
        pass

    @abstractmethod
    async def wait_till_timeout(self, locker: Locker) -> None:
        """
        Waits until the specified lock expires and then removes it.

        Args:
            locker (Locker): The lock entity containing expiration timestamp.
        """
        pass

    @abstractmethod
    async def acquire(self, key: str, expire_secs: int = 30) -> "LockWrapper":
        """
        Acquires a single lock, waiting for existing lock to expire if needed.

        Args:
            key (str): The unique identifier for the lock.
            expire_secs (int, optional): Lock expiration time in seconds. Defaults to 30.

        Returns:
            LockWrapper: Context manager for automatic lock cleanup.
        """
        pass

    @abstractmethod
    async def acquire_multiple(
        self, keys: List[str], expire_secs: int = 30
    ) -> "LockWrapper":
        """
        Acquires multiple locks atomically, waiting for all existing locks to expire.

        Args:
            keys (List[str]): List of unique identifiers for the locks.
            expire_secs (int, optional): Lock expiration time in seconds. Defaults to 30.

        Returns:
            LockWrapper: Context manager for automatic cleanup of all locks.

        Raises:
            Exception: If there is an error during the lock acquisition process.
        """
        pass


class LockWrapper:
    """
    Async context manager for automatic lock cleanup.

    Provides automatic removal of locks when exiting the context,
    ensuring locks are always released even if exceptions occur.

    Attributes:
        keys (List[str]): List of lock keys managed by this wrapper.
        service (ILockerService): Service instance used for lock operations.
    """

    def __init__(self, keys: str | List[str], service: ILockerService):
        """
        Initialize the lock wrapper with keys and service.

        Args:
            keys (str | List[str]): Single key or list of keys to manage.
            service (ILockerService): Service instance for lock operations.
        """
        self.keys = [keys] if isinstance(keys, str) else keys
        self.service = service

    async def __aenter__(self):
        """
        Enter the async context manager.

        Returns:
            LockWrapper: Self instance for use in 'async with' statements.
        """
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        """
        Exit the async context manager and clean up locks.

        Args:
            exc_type: Exception type if an exception occurred.
            exc_value: Exception value if an exception occurred.
            traceback: Traceback if an exception occurred.
        """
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
        return await self._locker_repo.find_one_async({Locker.F.KEY: key})

    async def remove_lock(self, key: str | List[str]) -> None:
        keys = [key] if isinstance(key, str) else key
        await self._locker_repo.delete_all_async({Locker.F.KEY: {"$in": keys}}, True)

    async def set_lock(self, key: str, expired_at: datetime) -> str:
        await self.remove_lock(key)
        lock_id = await self._locker_repo.insert_async(
            Locker(key=key, expired_at=expired_at)
        )
        return str(lock_id)

    async def wait_till_timeout(self, locker: Locker) -> None:
        datetime_now = datetime.now(timezone.utc)
        if locker.expired_at > datetime_now:
            wait_time = locker.expired_at - datetime_now
            if wait_time.total_seconds() > 0:
                await asyncio.sleep(wait_time.total_seconds())
        await self.remove_lock(locker.key)

    async def acquire(self, key: str, expire_secs: int = 30) -> LockWrapper:
        locker = await self.get_lock(key)
        expired_at = datetime.now(timezone.utc) + timedelta(seconds=expire_secs)
        if locker:
            await self.wait_till_timeout(locker)
        await self.set_lock(key, expired_at)
        return LockWrapper(key, self)

    async def acquire_multiple(
        self, keys: List[str], expire_secs: int = 30
    ) -> LockWrapper:
        lockers = await self._locker_repo.get_all_async(
            {Locker.F.KEY: {"$in": keys}},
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
