from typing import Optional, Tuple
from base64 import b64decode
from logging import getLogger
from fastapi.responses import JSONResponse
from starlette.requests import HTTPConnection
from starlette.authentication import (
    BaseUser,
    AuthenticationBackend,
    AuthCredentials,
    AuthenticationError,
)
from starlette.status import HTTP_401_UNAUTHORIZED
from ..container import Container, resolve
from ..core.constants import REQUEST_STATE_CONTAINER
from ..core.permissions import Permissions
from ..services.oauth import IOAuthService, OAuthError
from ..schemas.context import UserContext
from ..schemas.responses import ErrorResponse, ErrorResponseDetail


_LOGGER = getLogger(__name__)


class JwtAuthenticationBackend(AuthenticationBackend):
    def __extract_token(self, conn: HTTPConnection) -> Optional[str]:
        """
        Extract JWT token from Authorization header or query parameter.

        Supports both HTTP requests and WebSocket connections through HTTPConnection.

        Priority:
        1. Authorization: Bearer <token> header (for mobile apps and standard HTTP)
        2. ?token=<jwt> query parameter (for browsers, especially WebSocket)

        Args:
            conn: HTTPConnection instance (Request or WebSocket)

        Returns:
            JWT token string if found, None otherwise
        """
        # Try Authorization header first (for Android/iOS apps)
        authorization = conn.headers.get("Authorization")
        if authorization and authorization.startswith("Bearer "):
            token = authorization.replace("Bearer ", "").strip()
            if token:
                _LOGGER.debug("Token extracted from Authorization header")
                return token

        # Fallback to query parameter (for browsers)
        query_params = dict(conn.query_params)
        token = query_params.get("token")
        if token:
            _LOGGER.debug("Token extracted from query parameter")
            return token.strip()

        return None

    async def authenticate(
        self, conn: HTTPConnection
    ) -> Tuple[AuthCredentials, UserContext] | None:
        try:
            _LOGGER.debug("Starting JWT authentication...")
            if not (token := self.__extract_token(conn)):
                _LOGGER.debug("No Authorization header or token query parameter found.")
                return None

            container: Container = getattr(conn.state, REQUEST_STATE_CONTAINER, None)  # type: ignore
            if not container:
                _LOGGER.error("Dependency container not found in request state.")
                raise ValueError(
                    "Dependency Injection container not found in the request context. "
                    "Ensure that the container is properly set on 'request.state' before invoking this operation."
                )

            oauth = resolve(IOAuthService, container)
            user_context = await oauth.validate_jwt_async(token=token)
            if not user_context.id:
                raise AuthenticationError("Invalid user context: missing user ID")

            _LOGGER.debug("Token validated. User ID: %s", user_context.id)
            claims = await oauth.get_claims_async(user_context.id)
            if Permissions.AUTHENTICATED not in claims:
                claims.append(Permissions.AUTHENTICATED)

            _LOGGER.debug(
                "Claims retrieved for [UserId:%s] Total claims: %d",
                user_context.id,
                len(claims),
            )
            container.register(UserContext, instance=user_context)
            temctx = resolve(UserContext, container)
            _LOGGER.debug(f"UserContext from container: {temctx.id}")
            
            return AuthCredentials(claims), user_context
        except AuthenticationError as exc:
            raise exc

        except OAuthError as exc:
            _LOGGER.warning("JWT validation failed: %s", str(exc))
            raise AuthenticationError(str(exc))

        except Exception as exc:
            message = f"{type(exc).__name__}: {str(exc)}"
            _LOGGER.exception("JWT authentication failed: %s", message)
            raise AuthenticationError(message)


class BasicAuthenticationBackend(AuthenticationBackend):
    async def authenticate(
        self, conn: HTTPConnection
    ) -> Tuple[AuthCredentials, UserContext] | None:
        try:
            _LOGGER.debug("Starting Basic (API Key) authentication...")
            authorization = conn.headers.get("Authorization")
            if not authorization or not authorization.startswith("Basic "):
                _LOGGER.debug("No Authorization header or not a Basic token.")
                return None

            container: Container = getattr(conn.state, REQUEST_STATE_CONTAINER, None)  # type: ignore
            if not container:
                _LOGGER.error("Dependency container not found in request state.")
                raise ValueError(
                    "Dependency Injection container not found in the request context. "
                    "Ensure that the container is properly set on 'request.state' before invoking this operation."
                )
            oauth = resolve(IOAuthService, container)

            # Extract and decode Basic auth credentials
            authorization = authorization.replace("Basic ", "")
            authorization = b64decode(authorization).decode("utf-8")

            # Split into key_id:key_secret
            if ":" not in authorization:
                raise AuthenticationError(
                    "Invalid Basic auth format. Expected 'key_id:key_secret'"
                )

            key_id, key_secret = authorization.split(":", 1)

            if not key_id or not key_secret:
                raise AuthenticationError("API key ID and secret are required")

            # Validate API key using OAuth service
            user_context = await oauth.validate_apikey_async(key_id, key_secret)
            if not user_context.id:
                raise AuthenticationError("Invalid user context: missing user ID")

            _LOGGER.debug(
                "API Key validated. User ID: %s, Key ID: %s", user_context.id, key_id
            )

            # Get user claims
            claims = await oauth.get_claims_async(user_context.id)
            if Permissions.AUTHENTICATED not in claims:
                claims.append(Permissions.AUTHENTICATED)

            _LOGGER.debug(
                "Claims retrieved for API Key [UserId:%s] [KeyId:%s] Total claims: %d",
                user_context.id,
                key_id,
                len(claims),
            )

            container.register(UserContext, instance=user_context)
            return AuthCredentials(claims), user_context
        except AuthenticationError as exc:
            raise exc

        except OAuthError as exc:
            _LOGGER.warning("API Key validation failed: %s", str(exc))
            raise AuthenticationError(str(exc))

        except Exception as exc:
            message = f"{type(exc).__name__}: {str(exc)}"
            _LOGGER.exception("Basic authentication failed: %s", message)
            raise AuthenticationError(message)


class CombinedAuthBackend(AuthenticationBackend):
    """
    Attempts multiple authentication backends (e.g., JWT, Basic) in order.
    The first backend that returns a valid authentication result is used.
    """

    def __init__(self, *backends: AuthenticationBackend):
        self.backends = backends

    async def authenticate(
        self, conn: HTTPConnection
    ) -> Optional[Tuple[AuthCredentials, BaseUser]]:
        _LOGGER.debug("Starting combined authentication with multiple backends...")
        for backend in self.backends:
            _LOGGER.debug(
                "Attempting authentication via backend: %s", backend.__class__.__name__
            )
            result = await backend.authenticate(conn)
            if result is not None:
                _LOGGER.debug(
                    "Authentication succeeded via backend: %s",
                    backend.__class__.__name__,
                )
                return result

        _LOGGER.debug("No authentication backend succeeded for this request.")
        return None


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
    return JSONResponse(
        status_code=error_response.code,
        content=error_response.model_dump(by_alias=True, exclude_none=True),
    )
