from os import getenv
from ..application import AppBuilder
from ..middlewares.validate_client import ValidateClientMiddleware
from ..core.config import get_app_config
from . import __version__



_VERSION_RESTRICT_MESSAGE = getenv(
    "VERSION_RESTRICT_MESSAGE",
    "Please reload page for the latest version of the application.",
)
_CONFIG = get_app_config()

v1_builder = AppBuilder(version=__version__, title=f"{_CONFIG.project_name} Admin API v1")

v1_builder.add_middleware(
    ValidateClientMiddleware,
    order=400,
    # min_version="1.1.7",
    allowed_clients=[],
    restrict_message=_VERSION_RESTRICT_MESSAGE,
)
admin_v1 = v1_builder.build(True)
