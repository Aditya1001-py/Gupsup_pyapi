import logging
from os import getenv
from logging.handlers import RotatingFileHandler
from functools import wraps
from time import perf_counter_ns
from inspect import iscoroutinefunction
from pathlib import Path
from .config import get_log_config

_SETTINGS = get_log_config()


def setup_logging():
    """
    Simple logging setup - file logging locally, stdout for Docker.
    """
    # Simple environment detection
    log_level = getenv("LOG_LEVEL", "INFO")

    # Use appropriate format based on log level
    format_string = (
        _SETTINGS.debug_format
        if log_level.upper() == "DEBUG"
        else _SETTINGS.normal_format
    )

    formatter = logging.Formatter(format_string)

    # Create root logger for the app
    logger = logging.getLogger("app")
    logger.setLevel(log_level)
    logger.handlers.clear()  # Clear any existing handlers

    # Console handler (always present)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler (only if enabled in settings and file path is provided)
    if _SETTINGS.file_log and _SETTINGS.file_path:
        try:
            # Ensure directory exists
            file_path = Path(_SETTINGS.file_path)
            file_path.parent.mkdir(parents=True, exist_ok=True)

            file_handler = RotatingFileHandler(
                file_path, maxBytes=25 * 1024 * 1024, backupCount=5  # 25MB
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        except (PermissionError, OSError):
            # Can't write files - continue with console logging only
            pass

    # Prevent duplicate logs
    logger.propagate = False


def _format_duration_ns(duration_ns: int) -> str:
    remaining = duration_ns

    parts = []

    minutes, remaining = divmod(remaining, 60 * 1_000_000_000)
    if minutes:
        parts.append(f"{minutes}m")

    seconds, remaining = divmod(remaining, 1_000_000_000)
    if seconds:
        parts.append(f"{seconds}s")

    milliseconds, remaining = divmod(remaining, 1_000_000)
    if milliseconds:
        parts.append(f"{milliseconds}ms")

    microseconds, remaining = divmod(remaining, 1_000)
    if microseconds:
        parts.append(f"{microseconds}µs")

    if remaining:
        parts.append(f"{remaining}ns")

    return " ".join(parts)


def log_duration(logger: logging.Logger):
    def decorator(func):
        if iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                if not logger.isEnabledFor(logging.DEBUG):
                    return await func(*args, **kwargs)
                start = perf_counter_ns()
                result = await func(*args, **kwargs)
                duration_ns = perf_counter_ns() - start
                logger.info(
                    f"{func.__qualname__} executed in {_format_duration_ns(duration_ns)}"
                )
                return result

            return async_wrapper

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            if not logger.isEnabledFor(logging.DEBUG):
                return func(*args, **kwargs)
            start = perf_counter_ns()
            result = func(*args, **kwargs)
            duration_ns = perf_counter_ns() - start
            logger.info(
                f"{func.__qualname__} executed in {_format_duration_ns(duration_ns)}"
            )
            return result

        return sync_wrapper

    return decorator
