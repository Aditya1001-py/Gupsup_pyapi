from os import getenv
from ..application import AppBuilder
from ..api.v1.app.endpoints import router as app_router
from ..api.v1.devices.endpoints import router as devices_router
from ..api.v1.oauth.endpoints import router as oauth_router
from ..api.v1.users.endpoints import router as users_router
from ..api.v1.products.endpoints import router as products_router
from ..api.v1.cart.endpoints import router as cart_router
from ..api.v1.subscriptions.endpoints import router as subscriptions_router
from ..api.v1.razorpay.endpoints import router as razorpay_router
from ..api.v1.wallet.endpoints import router as wallet_router
from ..middlewares.validate_client import ValidateClientMiddleware
from ..core.config import get_app_config
from . import __version__


_VERSION_RESTRICT_MESSAGE = getenv(
    "VERSION_RESTRICT_MESSAGE",
    "आपका APP पुराना हो गया है। कृपया इसे अपडेट करें ताकि आप इसे इस्तेमाल कर सकें। अपडेट करने के लिए Play Store पर जाएं।",
)
_CONFIG = get_app_config()

_builder = AppBuilder(
    version=__version__,
    title=f"{_CONFIG.project_name} API v1",
    dependencies=AppBuilder.get_depends(),
)

_builder.add_middleware(
    ValidateClientMiddleware,
    order=400,
    # min_version="1.1.7",
    allowed_clients=[],
    restrict_message=_VERSION_RESTRICT_MESSAGE,
)

_builder.add_router(app_router)
_builder.add_router(devices_router)
_builder.add_router(oauth_router)
_builder.add_router(users_router)
_builder.add_router(products_router)
_builder.add_router(cart_router)
_builder.add_router(subscriptions_router)
_builder.add_router(razorpay_router)
_builder.add_router(wallet_router)
api_v1 = _builder.build(True)
