from ..application import AppBuilder
from .v1.oauth.endpoints import router as oauth_router
from .v1.users.endpoints import router as users_router

_v1_builder = AppBuilder(version="1.1.0", title="DrawFix Admin RestApi")

_v1_builder.add_router(oauth_router)
_v1_builder.add_router(users_router)
admin_v1 = _v1_builder.build(True)
