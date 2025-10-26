from os import getenv
from ..application import AppBuilder
from ..api.v1.app.endpoints import router as app_router
from ..api.v1.devices.endpoints import router as devices_router
from ..api.v1.leaders.endpoints import router as leaders_router
from ..api.v1.oauth.endpoints import router as oauth_router
from ..api.v1.parties.endpoints import router as parties_router
from ..api.v1.posters.endpoints import router as posters_router
from ..api.v1.products.endpoints import router as products_router
from ..api.v1.razorpay.endpoints import router as razorpay_router
from ..api.v1.states.endpoints import router as states_router
from ..api.v1.templates.endpoints import router as templates_router
from ..api.v1.users.endpoints import router as users_router
from ..api.v1.cart.endpoints import router as cart_router
from ..api.v1.categories.endpoints import router as categories_router
from ..api.v1.languages.endpoints import router as languages_router
from ..api.v1.flagrecords.endpoints import router as flagrecords_router
from ..api.v1.loggings.endpoints import router as loggings_router
from ..api.v1.subscriptions.endpoints import router as subscriptions_router
from ..middlewares.validate_client import ValidateClientMiddleware
from ..enums.common import ApiClient
from ..core.config import get_settings


from ..api.v2.posters.endpoints import router as posters_router_v2

_VERSION_RESTRICT_MESSAGE = getenv(
    "VERSION_RESTRICT_MESSAGE",
    "आपका APP पुराना हो गया है। कृपया इसे अपडेट करें ताकि आप इसे इस्तेमाल कर सकें। अपडेट करने के लिए Play Store पर जाएं।",
)
_SETTINGS = get_settings()

v1_builder = AppBuilder(
    version="1.1.0",
    title="DrawFix Android RestApi",
    # dependencies=[Depends(bearer_security), Depends(get_default_headers)],
)

v1_builder.add_middleware(
    ValidateClientMiddleware,
    order=400,
    min_version="1.1.7",
    allowed_clients=[ApiClient.ANDROID] if _SETTINGS.is_production else [],
    restrict_message=_VERSION_RESTRICT_MESSAGE,
)
v1_builder.add_router(app_router)
v1_builder.add_router(devices_router)
v1_builder.add_router(leaders_router)
v1_builder.add_router(oauth_router)
v1_builder.add_router(parties_router)
v1_builder.add_router(posters_router)
v1_builder.add_router(products_router)
v1_builder.add_router(razorpay_router)
v1_builder.add_router(states_router)
v1_builder.add_router(templates_router)
v1_builder.add_router(users_router)
v1_builder.add_router(cart_router)
v1_builder.add_router(categories_router)
v1_builder.add_router(languages_router)
v1_builder.add_router(flagrecords_router)
v1_builder.add_router(loggings_router)
v1_builder.add_router(subscriptions_router)
android_app_v1 = v1_builder.build(True)

v2_builder = AppBuilder(
    version="2.0.0",
    title="DrawFix Android RestApi",
)

v2_builder.add_middleware(
    ValidateClientMiddleware,
    order=400,
    min_version="1.1.7",
    allowed_clients=[ApiClient.ANDROID] if _SETTINGS.is_production else [],
    restrict_message=_VERSION_RESTRICT_MESSAGE,
)

v2_builder.add_router(posters_router_v2)
android_app_v2 = v2_builder.build(True)
