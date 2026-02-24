from os import getenv

from fastapi import Depends

from ..api.v1.app.endpoints import router as app_router
from ..api.v1.cart.endpoints import router as cart_router
from ..api.v1.devices.endpoints import router as devices_router
from ..api.v1.languages.endpoints import router as languages_router
from ..api.v1.oauth.endpoints import router as oauth_router
from ..api.v1.products.endpoints import router as products_router
from ..api.v1.razorpay.endpoints import router as razorpay_router
from ..api.v1.subscriptions.endpoints import router as subscriptions_router
from ..api.v1.users.endpoints import router as users_router
from ..application import AppBuilder
from ..container import get_default_headers
from ..core.config import get_settings
from ..middlewares.validate_client import ValidateClientMiddleware

_VERSION_RESTRICT_MESSAGE = getenv(
    "VERSION_RESTRICT_MESSAGE",
    "आपका APP पुराना हो गया है। कृपया इसे अपडेट करें ताकि आप इसे इस्तेमाल कर सकें। अपडेट करने के लिए Play Store पर जाएं।",
)
_SETTINGS = get_settings()

v1_builder = AppBuilder(
    version="1.1.0",
    title="DrawFix Android RestApi",
    dependencies=[Depends(get_default_headers)],
)

v1_builder.add_middleware(
    ValidateClientMiddleware,
    order=400,
    min_version="1.1.7",
    allowed_clients=[],
    restrict_message=_VERSION_RESTRICT_MESSAGE,
)
v1_builder.add_router(app_router)
v1_builder.add_router(devices_router)
v1_builder.add_router(oauth_router)
v1_builder.add_router(products_router)
v1_builder.add_router(razorpay_router)
v1_builder.add_router(users_router)
v1_builder.add_router(cart_router)
v1_builder.add_router(languages_router)
v1_builder.add_router(subscriptions_router)

android_app_v1 = v1_builder.build(True)



