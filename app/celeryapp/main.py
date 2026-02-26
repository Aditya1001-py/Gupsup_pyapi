from pathlib import Path
from celery import Celery
from kombu import Exchange, Queue
from logging import getLogger
from importlib import import_module
from ..core.config import get_celery_config
from .base import REGISTERED_TASKS

_LOGGER = getLogger(__name__)

# Initialize configuration safely
try:
    _CONFIG = get_celery_config()
    # Only RabbitMQ broker has prefix, Redis does not
    _PREFIX = (
        getattr(_CONFIG.broker, "prefix", "celery.")
        if _CONFIG and _CONFIG.broker
        else "celery."
    )
except Exception as e:
    _LOGGER.warning(f"Failed to load Celery config: {e}")
    _CONFIG = None
    _PREFIX = "celery."

# Exchange Configuration
_EXCHANGE_NAME = f"{_PREFIX}exchange"
_EXCHANGE = Exchange(_EXCHANGE_NAME, type="direct")

# Queue Names
DEFAULT_QUEUE = _PREFIX + "default"
LOW_PRIORITY_QUEUE = _PREFIX + "low.priority"
HIGH_PRIORITY_QUEUE = _PREFIX + "high.priority"


def _import_tasks(directory: str = "tasks") -> None:
    """Eagerly import all task modules to trigger subclass registration."""
    task_dir = (Path(__file__).parent / directory).resolve()

    # Check if directory exists
    if not task_dir.exists():
        _LOGGER.warning(f"Task directory '{directory}' does not exist at {task_dir}")
        return

    if not task_dir.is_dir():
        _LOGGER.warning(
            f"Task path '{directory}' exists but is not a directory at {task_dir}"
        )
        return

    # Check for Python files in the directory
    py_files = list(task_dir.rglob("*.py"))
    if not py_files:
        _LOGGER.info(f"No Python files found in task directory '{directory}'")
        return

    for py_file in py_files:
        # Skip __init__.py and private files
        if py_file.name.startswith("_") or py_file.name == "__init__.py":
            continue

        # Convert the file path to a module name
        relative_path = py_file.relative_to(task_dir.parent.parent.parent)
        module_name = ".".join(relative_path.with_suffix("").parts)

        try:
            # Dynamically import the module
            import_module(module_name)
            _LOGGER.info(f"Successfully loaded module: {module_name}")
        except Exception as e:
            _LOGGER.exception(f"Failed to load module '{module_name}': {e}")


def initialize() -> Celery:
    if not _CONFIG:
        raise RuntimeError("Celery configuration not available")

    # Import tasks
    _import_tasks("tasks")
    _import_tasks("periodictasks")

    _broker_url = (
        _CONFIG.broker.amqp_url
        if _CONFIG.is_rabbitmq_broker
        else _CONFIG.broker.connection_string
    )
    _app = Celery(
        "celerytasks", broker=_broker_url, backend=_CONFIG.backend.connection_string
    )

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

    # Register all tasks and collect periodic task configurations
    beat_schedule = {}
    for task in REGISTERED_TASKS:
        _app.register_task(task())

        # Collect periodic tasks configuration
        if hasattr(task, "__periodic__"):
            periodic_config = task.__periodic__
            task_name = task.name if hasattr(task, "name") else task.__name__
            beat_schedule[task_name] = {
                "task": task_name,
                "schedule": periodic_config.get("schedule", 60),
                "args": periodic_config.get("args", ()),
                "kwargs": periodic_config.get("kwargs", {}),
            }

    # Update beat_schedule if we have periodic tasks
    if beat_schedule:
        _app.conf.update(beat_schedule=beat_schedule)

    return _app


# Module-level app initialization
app = None
if _CONFIG and _CONFIG.enabled:
    try:
        app = initialize()
        _LOGGER.info("Celery app initialized successfully")
    except Exception as e:
        _LOGGER.error(f"Failed to initialize Celery app: {e}")
        app = None
else:
    _LOGGER.info("Celery is disabled in the configuration")


def get_celery_app():
    """Get the initialized Celery app instance."""
    if app is None:
        raise RuntimeError("Celery app is not initialized")
    return app
