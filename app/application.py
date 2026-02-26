from typing import Callable, Dict, List, Tuple, Type

from fastapi import APIRouter, FastAPI, Depends
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.security import HTTPBearer, HTTPBasic
from starlette.middleware import Middleware
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from .container import initialize_container, resolve, get_default_headers
from .core.config import AppConfig
from .core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    value_error_exception_handler,
    unhandled_exception_handler,
    HTTPException,
)
from logging import getLogger
from .core.security import JwtAuthenticationBackend, authentication_error_handler
# from .dependencies.fastapi import bearer_security, get_default_headers
from .middlewares.exception_handler import ExceptionHandlerMiddleware
from .middlewares.request_context import RequestContextMiddleware
from .middlewares.response_etag import ResponseETagMiddleware
from .schemas.responses import ApiJSONResponse

_LOGGER = getLogger(__name__)
_MAIN_APP_MIDDLEWARE = {RequestContextMiddleware.__name__, ExceptionHandlerMiddleware.__name__}


class AppBuilder:
    """
    A builder-style wrapper for assembling FastAPI app components
    before constructing the app via `.build()`.
    """

    def __init__(self, *args, **kwargs):
        self._sub_app = False
        self._app_args = args
        self._app_kwargs = kwargs
        self._routers: List[Tuple[APIRouter, dict]] = []

        # Store as dict of {middleware class name: (order, Middleware instance)}
        self._middlewares: Dict[str, Tuple[int, Middleware]] = {}
        self._exception_handlers: Dict[Type[Exception], Callable] = {}
        self._container = initialize_container()

    @staticmethod
    def get_depends() -> List[Depends]:
        """
        Returns the list of mandatory dependencies for the application.

        These dependencies include HTTP Bearer and Basic authentication,
        as well as default headers. This method can be used to retrieve
        the standard dependencies for inclusion in FastAPI app configurations.

        Returns:
          List[Depends]: A list of FastAPI Depends instances for mandatory dependencies.
        """
        return [
            Depends(HTTPBearer(auto_error=False)),
            Depends(HTTPBasic(auto_error=False)),
            Depends(get_default_headers),
        ]

    def _organize_middlewares(self) -> None:
        """
        Organizes and sets up middleware for the application.

        This method builds a middleware list depending on whether the current app is a sub-app
        or the main app. It applies default middlewares such as CORS, ETag, GZip, authentication,
        request context, and exception handling based on app type.

        It also merges user-defined middlewares, ensuring:
        - Default middlewares are not overridden unless explicitly defined.
        - Only non-main app middlewares from user input are appended to the list.

        Final middleware order is preserved based on specified priority values.
        """

        settings = resolve(AppConfig, self._container)
        cors_origins = (
            [origin.strip() for origin in settings.cors_origins]
            if settings.cors_origins
            else ["*"]
        )

        _list = (
            [
                (100, Middleware(ResponseETagMiddleware)),
                (200, Middleware(GZipMiddleware, minimum_size=500)),
                (
                    300,
                    Middleware(
                        AuthenticationMiddleware,
                        backend=JwtAuthenticationBackend(),
                        on_error=authentication_error_handler,
                    ),
                ),
                (
                    500,
                    Middleware(
                        CORSMiddleware,
                        allow_origins=cors_origins,
                        allow_credentials=True,
                        allow_methods=["*"],
                        allow_headers=["*"],
                    ),
                ),
            ]
            if self._sub_app
            else [
                (600, Middleware(RequestContextMiddleware, container=self._container)),
                (700, Middleware(ExceptionHandlerMiddleware)),
            ]
        )

        middlewares: Dict[str, Tuple[int, Middleware]] = {}
        for order, middleware in _list:
            middleware_name = getattr(middleware.cls, "__name__", str(middleware.cls))
            if middleware_name not in self._middlewares:
                middlewares[middleware_name] = (order,middleware)

        # Add user-defined middlewares (excluding duplicates for main app ones)
        for key, value in self._middlewares.items():
            if value[1].cls.__name__ not in _MAIN_APP_MIDDLEWARE:
                middlewares[key] = value

        self._middlewares = middlewares

    def add_router(self, router: APIRouter, **kwargs) -> "AppBuilder":
        """
        Registers a FastAPI APIRouter instance with optional routing parameters.

        This method stores the router along with any additional keyword arguments
        (like `prefix`, `tags`, `dependencies`, etc.) for later inclusion in the app.

        Args:
          router (APIRouter): The router to be included in the application.
          **kwargs: Additional parameters to customize the router inclusion.

        Returns:
          AppBuilder: The current AppBuilder instance for method chaining.
        """

        self._routers.append((router, kwargs))
        return self

    def add_middleware(
        self, middleware_class: Type[BaseHTTPMiddleware], order: int = 101, **kwargs
    ) -> "AppBuilder":
        """
        Registers a custom middleware to the application with an optional execution order.

        Ensures that the same middleware is not registered more than once by class name.
        Middleware is stored with an order value that defines execution priority.

        Args:
          middleware_class (Type[BaseHTTPMiddleware]): The middleware class to be added.
          order (int, optional): Execution priority of the middleware. Lower runs earlier. Defaults to 101.
          **kwargs: Additional arguments passed to the middleware constructor.

        Returns:
          AppBuilder: The current AppBuilder instance for method chaining.
        """

        key = middleware_class.__name__
        if key not in self._middlewares:
            self._middlewares[key] = (order, Middleware(middleware_class, **kwargs))
        return self

    def add_exception_handler(
        self, exc_class: Type[Exception], handler: Callable
    ) -> "AppBuilder":
        """
        Registers a custom exception handler for a specific exception class.

        This allows centralized handling of exceptions with custom logic
        during request processing.

        Args:
          exc_class (Type[Exception]): The exception class to handle.
          handler (Callable): A function that processes the exception and returns a response.

        Returns:
          AppBuilder: The current AppBuilder instance for method chaining.
        """
        self._exception_handlers[exc_class] = handler
        return self

    def build(self, sub_app: bool = False) -> FastAPI:
        """
        Constructs and returns a FastAPI application instance with all
        configured middlewares, routers, dependencies, and exception handlers.

        This method merges user-defined and mandatory global dependencies,
        applies middlewares in sorted order based on priority,
        registers all routers, and attaches exception handlers.

        Args:
          sub_app (bool, optional): Indicates whether the app being built is a
            sub-application (e.g., mounted into another app). Defaults to False.

        Returns:
          FastAPI: A fully constructed and configured FastAPI app instance.
        """

        self._sub_app = sub_app
        seen_deps = set()
        merged_deps = [
            dep
            for dep in self._app_kwargs.pop("dependencies",[])
            if (key := getattr(dep, "dependency", dep)) not in seen_deps
            and not seen_deps.add(key)
        ]

        self._app_kwargs["dependencies"] = merged_deps
        self._app_kwargs["default_response_class"] = ApiJSONResponse

        app = FastAPI(*self._app_args, **self._app_kwargs)

        # Apply all middlewares in sorted order
        self._organize_middlewares()
        for _, middleware in sorted(self._middlewares.values(), key=lambda x: x[0]):
            app.add_middleware(middleware.cls, *middleware.args ,**middleware.kwargs)
        _LOGGER.debug("Middleware initilizeds Count: %d", len(self._middlewares))

        # Add routers
        for router, options in self._routers:
            app.include_router(router, **options)

        # Add exception handlers (with optional mandatory ones)
        exception_handlers: Dict[Type[Exception], Callable] = {
            HTTPException: http_exception_handler,
            RequestValidationError: validation_exception_handler,
            ResponseValidationError: validation_exception_handler,
            ValueError: value_error_exception_handler,
            Exception: unhandled_exception_handler,
            **self._exception_handlers,
        }

        for exc_class, handler in exception_handlers.items():
            app.add_exception_handler(exc_class, handler)

        return app


