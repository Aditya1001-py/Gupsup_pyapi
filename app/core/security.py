from typing import Tuple
from fastapi.responses import JSONResponse
from starlette.requests import HTTPConnection
from starlette.authentication import (
    AuthenticationBackend,
    AuthCredentials,
    AuthenticationError,
)
from starlette.status import HTTP_401_UNAUTHORIZED
from ..dependencies.container import Container, resolve
from ..core.constants import REQUEST_STATE_CONTAINER
from ..core.logging import get_logger
from ..core.permissions import Permissions
from ..services.oauth import IOAuthService
from ..dtos.contexts import UserContext
from ..schemas.responses import ErrorResponse, ErrorResponseDetail
from ..helpers.mixpanel import IMixpanelClient


_LOGGER = get_logger(__name__)


class JwtAuthenticationBackend(AuthenticationBackend):
    async def authenticate(
        self, conn: HTTPConnection
    ) -> Tuple[AuthCredentials, UserContext] | None:
        try:
            _LOGGER.debug("Starting JWT authentication...")
            authorization = conn.headers.get("Authorization")
            if not authorization or not authorization.startswith("Bearer "):
                _LOGGER.debug("No Authorization header or not a Bearer token.")
                return None

            container: Container = getattr(conn.state, REQUEST_STATE_CONTAINER, None)  # type: ignore
            if not container:
                _LOGGER.error("Dependency container not found in request state.")
                raise ValueError(
                    "Dependency Injection container not found in the request context. "
                    "Ensure that the container is properly set on 'request.state' before invoking this operation."
                )
            oauth = resolve(IOAuthService, container)

            token = authorization.replace("Bearer ", "")
            user_result = await oauth.validate_jwt_async(token=token)
            if not user_result.succeeded or user_result.data is None:
                messages = user_result.messages or ["Unauthorized: Invalid token."]
                _LOGGER.warning("JWT validation failed: %s", messages)
                raise AuthenticationError(", ".join(messages))

            user_id = str(user_result.data.id)
            _LOGGER.debug("Token validated. User ID: %s", user_id)

            claim_result = await oauth.get_claims_async(user_id)
            if not claim_result.succeeded:
                messages = claim_result.messages or [
                    "Unauthorized: Cannot load user claims."
                ]
                _LOGGER.warning(
                    "Failed to retrieve claims for user %s: %s", user_id, messages
                )
                raise AuthenticationError(", ".join(messages))

            claims = claim_result.data or []
            if Permissions.AUTHENTICATED not in claims:
                claims.append(Permissions.AUTHENTICATED)

            _LOGGER.debug("Claims retrieved for [UserId:%s] Total claims: %d", user_id, len(claims))

            # Register UserContext instance in container
            container.register(UserContext, instance=user_result.data)
            mixpanel = resolve(IMixpanelClient, container)
            mixpanel.identify(user_id)
          
            return AuthCredentials(claims), user_result.data
        except AuthenticationError as exc:
            raise exc
        except Exception as exc:
            message = f"{type(exc).__name__}: {str(exc)}"
            _LOGGER.exception("JWT authentication failed: %s", message)
            raise AuthenticationError(message)


def authentication_error_handler(
    conn: HTTPConnection, exc: AuthenticationError
) -> JSONResponse:
    _LOGGER.debug("Handling AuthenticationError for URL: %s", conn.url)
    error_response = ErrorResponse(
        code=HTTP_401_UNAUTHORIZED,
        description=str(exc),
        source="AuthenticationMiddleware",
        details=ErrorResponseDetail(
            url=str(conn.url), method=str(conn.scope["method"])
        ),
    )

    _LOGGER.debug("Returning authentication error response: %s", error_response)
    return JSONResponse(
        status_code=error_response.code,
        content=error_response.model_dump(by_alias=True, exclude_none=True),
    )
