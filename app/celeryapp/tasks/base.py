from typing import Any
from celery import Task
from asgiref.sync import async_to_sync
from abc import ABC, abstractmethod
from inspect import iscoroutinefunction
from ...core.logging import get_logger
from ...dependencies.container import initialize_container
from ...dtos.contexts import UserContext
from ...enums.common import AuthProvider

REGISTERED_TASKS: set[type] = set()


class BaseTask(Task, ABC):

    def __init__(self):
        super().__init__()
        self.logger = get_logger(self.__class__.__name__)

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.__dict__.get("__abstract__", False):
            return

        # Ensure 'run' is overridden and async
        run_func = cls.__dict__.get("run_async")
        if run_func is None or not iscoroutinefunction(run_func):
            raise TypeError(
                f"❌ Task class '{cls.__name__}' must override 'async def run_async(self, *args, **kwargs)'"
            )

        REGISTERED_TASKS.add(cls)

    def __call__(self, *args, **kwargs):
        from celery.app.task import _task_stack  # Avoid circular imports

        _task_stack.push(self)
        self.push_request(args=args, kwargs=kwargs)

        try:
            container = initialize_container()
            container.register(
                UserContext,
                instance=UserContext(
                    id="6828642e5ac6ef83cc6d8036",
                    login_id="6828657af874cdd6cfedd7bd",
                    username="backgroundtask",
                    first_name="Background",
                    last_name="Task",
                    email_id="backgroundtask@drawfix.in",
                    provider=AuthProvider.DEFAULT,
                    provider_key="backgroundtask@drawfix.in",
                ),
            )
            self.container = container
            return self.run(*args, **kwargs)
        finally:
            self.pop_request()
            _task_stack.pop()

    def on_success(self, retval: Any, task_id: str, args: tuple, kwargs: dict):
        self.logger.info(
            f"✅ Task '{self.name}' (ID: {task_id}) succeeded. "
            f"Result: {retval} | Args: {args} | Kwargs: {kwargs}"
        )

    def on_failure(
        self, exc: Exception, task_id: str, args: tuple, kwargs: dict, einfo
    ):
        # self.logger.error(
        #   f"❌ Task '{self.name}' (ID: {task_id}) failed. "
        #   f"Exception: {exc} | Args: {args} | Kwargs: {kwargs} | Traceback: {einfo}"
        # )
        print(f"Task Error: {task_id}")

    def on_retry(self, exc: Exception, task_id: str, args: tuple, kwargs: dict, einfo):
        self.logger.warning(
            f"🔁 Task '{self.name}' (ID: {task_id}) is being retried. "
            f"Exception: {exc} | Args: {args} | Kwargs: {kwargs} | Traceback: {einfo}"
        )

    def resolve(self, service_key, **kwargs):
        return self.container.resolve(service_key=service_key, kwargs=kwargs)

    def run(self, *args, **kwargs):
        try:
            result = async_to_sync(self.run_async)(*args, **kwargs)
            print(f"Here Called {result}")
            return
        except Exception as exc:
            print(f"Here Called Exs {str(exc)}")
            # retries = getattr(self.request, 'retries', 0)
            # if retries < self.max_retries:
            #   raise self.retry(exc=exc, countdown=5)
            # raise  # no more retries, fail the task
            raise self.retry(countdown=5, max_retries=2)

    @abstractmethod
    async def run_async(self, *args, **kwargs):
        raise NotImplementedError("Subclasses must implement this method")
