from punq import Container
from typing import Callable, Dict, List, Optional, Union
from fastapi import HTTPException, Header, Request
from fastapi.security import HTTPBearer
from starlette.status import (
    HTTP_403_FORBIDDEN,
    HTTP_401_UNAUTHORIZED,
    HTTP_400_BAD_REQUEST,
)

from ..core.constants import (
    LOCALHOST_IPS,
    REQUEST_HEADER_API_CLIENT,
    REQUEST_HEADER_CLIENT_VERSION,
    REQUEST_HEADER_LANGUAGE_ID,
    REQUEST_STATE_SKIP_ETAG,
    REQUEST_STATE_CONTAINER,
)


bearer_security = HTTPBearer(auto_error=False)


def allow_localhost_only(request: Request) -> None:
    """Dependency that restricts access to routes only for requests from localhost."""
    xff = request.headers.get("X-Forwarded-For")
    client_ip = (
        xff.split(",")[0].strip()
        if xff
        else request.client.host if request.client else "::1"
    )
    if client_ip in LOCALHOST_IPS:
        return

    raise HTTPException(
        status_code=HTTP_403_FORBIDDEN,
        detail="You do not have the necessary permissions to access this resource.",
    )


def authorize(
    permissions: Optional[Union[List[str], str]] = None, require_all: bool = False
) -> Callable:
    """
    Dependency function to enforce authorization based on the required permissions.

    Args:
      permissions (Optional[Union[List[str], str]]): Required permission(s). Can be a string or list of strings.
      require_all (bool):
        - True: all permissions must be present.
        - False (default): at least one permission must be present.

    Raises:
      HTTPException:
        - 401 if the user is not authenticated.
        - 403 if the user lacks required permissions.

    Returns:
      Callable: A FastAPI dependency callable to be used with Depends.
    """

    def dependency(request: Request):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Unauthorized access. Please provide valid credentials.",
            )

        if not permissions:
            return

        scopes = get_permissions(request)
        check = all if require_all else any
        perms = [permissions] if isinstance(permissions, str) else permissions
        if check(p in scopes for p in perms):
            return

        raise HTTPException(
            status_code=HTTP_403_FORBIDDEN,
            detail="You do not have the necessary permissions to access this resource.",
        )

    return dependency


def skip_etag(request: Request) -> None:
    """
    Marks the current request to skip ETag validation.

    This is typically used for routes where caching should be bypassed,
    such as dynamic or real-time responses.
    """
    setattr(request.state, REQUEST_STATE_SKIP_ETAG, True)


def get_default_headers(
    api_client: str = Header(None, alias=REQUEST_HEADER_API_CLIENT),
    client_version: str = Header(None, alias=REQUEST_HEADER_CLIENT_VERSION),
    language_id: str = Header(None, alias=REQUEST_HEADER_LANGUAGE_ID),
) -> Dict[str, Optional[str]]:
    """
    Extracts default headers commonly used for client metadata.

    Args:
      api_client (str): The API client type (e.g., web, mobile).
      client_version (str): The version of the client app.

    Returns:
      Dict[str, Optional[str]]: Dictionary containing client metadata headers.
    """

    return {
        REQUEST_HEADER_API_CLIENT: api_client,
        REQUEST_HEADER_CLIENT_VERSION: client_version,
        REQUEST_HEADER_LANGUAGE_ID: language_id,
    }


def get_container(request: Request) -> Container:
    """
    Retrieves the dependency injection container from the request state.

    Args:
      request (Request): The current FastAPI request object.

    Returns:
      Container: The DI container instance for the current request.

    Raises:
      RuntimeError: If the DI container is not found in the request state.
    """
    container = getattr(request.state, REQUEST_STATE_CONTAINER, None)
    if container is None:
        raise RuntimeError(
            "Dependency injection container not found in request.state. "
            "Make sure 'InjectContainerMiddleware' is added before accessing this dependency."
        )

    return container


def get_language_id(
    language_id: str = Header(..., alias=REQUEST_HEADER_LANGUAGE_ID)
) -> str:
    """
    FastAPI dependency that validates the presence and format of the 'X-Language-Id' header.

    Args:
      language_id (str): The value of the X-Language-Id header (automatically injected by FastAPI).

    Returns:
      str: The validated 24-character language ID.

    Raises:
      HTTPException:
        - If the header is missing.
        - If the value is not a valid 24-character ID (e.g., MongoDB ObjectId format).
    """
    if len(language_id) != 24:
        raise HTTPException(
            status_code=HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid '{REQUEST_HEADER_LANGUAGE_ID}': "
                f"Expected a 24-character ID (e.g., MongoDB ObjectId), got {len(language_id)} characters."
            ),
        )

    return language_id


def get_permissions(request: Request) -> List[str]:
    """
    Extracts a list of permission scopes from the authenticated request.

    Args:
      request (Request): The incoming FastAPI request object.

    Returns:
      List[str]: A list of permission scopes if available, otherwise an empty list.
    """
    scopes = getattr(request.auth, "scopes", None)
    if isinstance(scopes, list):
        return scopes

    return []
