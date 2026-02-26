from typing import Any, ClassVar, Tuple, Type
from celery import Task
from asgiref.sync import async_to_sync
from abc import ABC
from inspect import iscoroutinefunction
from logging import getLogger
from celery.exceptions import Retry
from ..container import initialize_container

REGISTERED_TASKS: set[type] = set()


class BaseTask(Task, ABC):
    """Base Celery task supporting both async and sync execution with DI and retry logic."""

    __abstract__: ClassVar[bool] = True

    # Default retry configuration
    autoretry_for: Tuple[Type[Exception], ...] = (Exception,)
    retry_kwargs = {"max_retries": 3, "countdown": 5}
    retry_backoff: bool = True
    retry_jitter: bool = True

    def __init__(self):
        super().__init__()
        self.logger = getLogger(self.__class__.__name__)
        self.container = None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

        if cls.__dict__.get("__abstract__", False):
            return

        run_async = cls.__dict__.get("run_async")
        run_sync = cls.__dict__.get("run")

        has_sync_implementation = run_sync and run_sync is not BaseTask.run
        has_async_implementation = run_async and run_async is not BaseTask.run_async

        if not has_sync_implementation and not has_async_implementation:
            raise TypeError(
                f"Task '{cls.__name__}' must implement either 'run()' or 'async def run_async()'"
            )

        if has_async_implementation and not iscoroutinefunction(run_async):
            raise TypeError(f"'run_async' in '{cls.__name__}' must be async.")

        REGISTERED_TASKS.add(cls)

    def __call__(self, *args, **kwargs):
        """
        Handles container init, chooses async/sync execution automatically,
        and preserves Celery's retry mechanism.
        """
        from celery.app.task import _task_stack  # avoid circular import

        _task_stack.push(self)
        self.push_request(args=args, kwargs=kwargs)

        try:
            self.container = initialize_container(True)

            # Check if the class has overridden run_async (not just inherited the base implementation)
            if (
                hasattr(self.__class__, "run_async")
                and self.__class__.run_async is not BaseTask.run_async
                and iscoroutinefunction(self.run_async)
            ):
                return async_to_sync(self._safe_execute_async)(*args, **kwargs)
            return self._safe_execute_sync(*args, **kwargs)

        finally:
            self.pop_request()
            _task_stack.pop()

    # ------------------------
    # Safe Execution Wrappers
    # ------------------------

    def _safe_execute_sync(self, *args, **kwargs):
        """Executes sync tasks with built-in retry logic."""
        try:
            return self.run(*args, **kwargs)
        except Retry:
            raise
        except self.autoretry_for as exc:
            self.logger.warning(f"Retrying sync task '{self.name}' due to: {exc}")
            raise self.retry(exc=exc, **self.retry_kwargs)
        except Exception as exc:
            self.logger.exception(f"Sync task '{self.name}' failed: {exc}")
            raise

    async def _safe_execute_async(self, *args, **kwargs):
        """Executes async tasks with built-in retry logic."""
        try:
            return await self.run_async(*args, **kwargs)
        except Retry:
            raise
        except self.autoretry_for as exc:
            self.logger.warning(f"Retrying async task '{self.name}' due to: {exc}")
            raise self.retry(exc=exc, **self.retry_kwargs)
        except Exception as exc:
            self.logger.exception(f"Async task '{self.name}' failed: {exc}")
            raise

    # ------------------------
    # Celery Lifecycle Hooks
    # ------------------------

    def on_success(self, retval: Any, task_id: str, args: tuple, kwargs: dict):
        self.logger.info(
            f"Task '{self.name}' (ID: {task_id}) succeeded | Result: {retval}"
        )

    def on_failure(
        self, exc: Exception, task_id: str, args: tuple, kwargs: dict, einfo
    ):
        self.logger.error(
            f"Task '{self.name}' (ID: {task_id}) failed | Exception: {exc} | Traceback: {einfo}"
        )

    def on_retry(self, exc: Exception, task_id: str, args: tuple, kwargs: dict, einfo):
        self.logger.warning(
            f"Task '{self.name}' (ID: {task_id}) retried | Exception: {exc}"
        )

    # ------------------------
    # Entrypoints (Optional)
    # ------------------------

    def run(self, *args, **kwargs):
        """Optional synchronous entrypoint — can be overridden in subclasses."""
        raise NotImplementedError(
            f"Task '{self.__class__.__name__}' must implement either 'run()' or 'run_async()'"
        )

    async def run_async(self, *args, **kwargs):
        """Optional asynchronous entrypoint — can be overridden in subclasses."""
        raise NotImplementedError(
            f"Task '{self.__class__.__name__}' must implement either 'run()' or 'run_async()'"
        )
