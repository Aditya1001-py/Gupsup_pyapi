from pathlib import Path
from celery import Celery
from kombu import Exchange, Queue
from importlib import import_module
from ..core.config import get_celery_settings
from ..core.logging import get_logger
from .tasks.base import REGISTERED_TASKS

_LOGGER = get_logger(__name__)
_settings = get_celery_settings()

# Exchange Configuration
_PREFIX = _settings.rabbitmq_prefix.lower()
_EXCHANGE_NAME = f"{_PREFIX}exchange"
_EXCHANGE = Exchange(_EXCHANGE_NAME, type="direct")

# Queue Names
DEFAULT_QUEUE = _PREFIX + "default"
LOW_PRIORITY_QUEUE = _PREFIX + "low.priority"
HIGH_PRIORITY_QUEUE = _PREFIX + "high.priority"


def _import_tasks(directory: str = "tasks") -> None:
    """Eagerly import all task modules to trigger subclass registration."""
    task_dir = (Path(__file__).parent / directory).resolve()

    for py_file in task_dir.rglob("*.py"):
        # Skip __init__.py and private files
        if py_file.name.startswith("_") or py_file.name == "__init__.py":
            continue

        # Convert the file path to a module name
        relative_path = py_file.relative_to(task_dir.parent.parent.parent)
        module_name = ".".join(relative_path.with_suffix("").parts)

        try:
            # Dynamically import the module
            import_module(module_name)
            _LOGGER.info(f"✔️ Successfully loaded module: {module_name}")
        except Exception as e:
            _LOGGER.exception(f"❌ Failed to load module '{module_name}': {e}")


def initialize() -> Celery:
    # Import tasks
    _import_tasks("tasks")
    _import_tasks("periodictasks")
    _import_tasks("razorpaywebhooks")

    _mongodb_url = f"{_settings.mongo_url}/{_settings.mongo_db}"
    _app = Celery("celerytasks", broker=_settings.rabbitmq_url, backend=_mongodb_url)

    _app.conf.update(
        # Message Serialization
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        # Timezone and Prefetching
        timezone="UTC",
        enable_utc=True,
        worker_prefetch_multiplier=1,
        # Default Task Routing
        task_default_exchange=_EXCHANGE_NAME,
        task_default_exchange_type="direct",
        task_default_queue=DEFAULT_QUEUE,
        task_default_routing_key=DEFAULT_QUEUE,
        # Task Queues
        task_queues=[
            Queue(DEFAULT_QUEUE, _EXCHANGE, routing_key=DEFAULT_QUEUE),
            Queue(LOW_PRIORITY_QUEUE, _EXCHANGE, routing_key=LOW_PRIORITY_QUEUE),
            Queue(HIGH_PRIORITY_QUEUE, _EXCHANGE, routing_key=HIGH_PRIORITY_QUEUE),
        ],
        # Other configs
        acks_late=True,
        beat_schedule={},
        broker_connection_retry=True,
        broker_connection_retry_on_startup=True,
    )

    # Register all tasks
    for task in REGISTERED_TASKS:
        _app.register_task(task())

        # Register periodic tasks
        if hasattr(task, "__periodic__"):
            periodic_config = task.__periodic__
            task_name = task.name if hasattr(task, "name") else task.__name__
            _app.conf.beat_schedule[task_name] = {
                "task": task_name,
                "schedule": periodic_config.get("schedule", 60),
                "args": periodic_config.get("args", ()),
                "kwargs": periodic_config.get("kwargs", {}),
            }

    return _app


app = initialize()
_LOGGER.info("✅ Celery app initialized successfully")
