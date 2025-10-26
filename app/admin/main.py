from ..application import AppBuilder
from .v1.oauth.endpoints import router as oauth_router
from .v1.users.endpoints import router as users_router
from .v1.posters.endpoints import router as posters_router
from .v1.categories.endpoints import router as categories_router
from .v1.languages.endpoints import router as languages_router
from .v1.parties.endpoints import router as parties_router
from .v1.states.endpoints import router as states_router

_v1_builder = AppBuilder(version="1.1.0", title="DrawFix Admin RestApi")

_v1_builder.add_router(oauth_router)
_v1_builder.add_router(users_router)
_v1_builder.add_router(posters_router)
_v1_builder.add_router(categories_router)
_v1_builder.add_router(languages_router)
_v1_builder.add_router(parties_router)
_v1_builder.add_router(states_router)
admin_v1 = _v1_builder.build(True)
