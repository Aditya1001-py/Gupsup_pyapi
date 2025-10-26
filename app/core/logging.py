import sys
import logging
from functools import wraps
from time import perf_counter_ns
from inspect import iscoroutinefunction
from logging.handlers import RotatingFileHandler
from .config import get_log_settings

_settings = get_log_settings()


class LevelSwitchFormatter(logging.Formatter):
    debug_fmt = "%(levelname)s: %(asctime)s - %(name)s:%(lineno)d — %(message)s"
    normal_fmt = "%(levelname)s: %(asctime)s - %(name)s — %(message)s"

    def format(self, record):
        orig_fmt = self._style._fmt
        self._style._fmt = (
            self.debug_fmt if record.levelno == logging.DEBUG else self.normal_fmt
        )
        result = super().format(record)
        self._style._fmt = orig_fmt
        return result


def get_logger(name: str) -> logging.Logger:
    """
    Configures and returns a logger instance with settings from LogSettings.
    Supports both file-based and stdout logging.
    """
    logger = logging.getLogger(name)
    logger.setLevel(_settings.level.upper())
    logger.handlers.clear()

    if _settings.file_log and _settings.file_path:
        file_handler = RotatingFileHandler(
            filename=_settings.file_path,
            maxBytes=25 * 1024 * 1024,  # 5 MB
            backupCount=5,
        )
        file_handler.setFormatter(LevelSwitchFormatter())
        file_handler.setLevel(getattr(logging, _settings.level.upper(), logging.INFO))
        logger.addHandler(file_handler)
    else:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(LevelSwitchFormatter())
        stream_handler.setLevel(getattr(logging, _settings.level.upper(), logging.INFO))
        logger.addHandler(stream_handler)

    return logger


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
