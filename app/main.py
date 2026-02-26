from fastapi import FastAPI, Depends
from contextlib import asynccontextmanager
from .core.cache import ICacheStore
from .schemas.responses import MessageResponse
from .container import Container, resolve, skip_etag, get_container
from .application import AppBuilder
from logging import getLogger
from .api.main import api_v1
from .admin.main import admin_v1
from .celeryapp.main import app as celeryapp
from .websocket import WebSocketConnectionManager

_LOGGER = getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app."""
    _LOGGER.info("Starting up...")
    # Verify Celery is ready for scheduling tasks
    if celeryapp:
        _LOGGER.info("Celery app is available for task scheduling")

    _WS_MANAGER = WebSocketConnectionManager.get_instance()
    _WS_MANAGER.start_pubsub_listener()
    _LOGGER.info("WebSocket pub/sub listener started")

    yield

    # Stop WebSocket pub/sub listener
    _WS_MANAGER.stop_pubsub_listener()
    _LOGGER.info("WebSocket pub/sub listener stopped")
    _LOGGER.info("Shutting down...")

app = AppBuilder(title="Drawfix RestApi").build()
app.mount(path="/v1", app=api_v1)
app.mount(path="/admin/v1", app=admin_v1)


@app.get("/", dependencies=[Depends(skip_etag)])
async def root():
    messages = ["Drawfix api working fine."]
    return MessageResponse(messages=messages)


@app.post(path="/clear-cache")
async def clear_cache(
    container: Container = Depends(get_container),
) -> MessageResponse:
    cache_store = resolve(ICacheStore, container)
    await cache_store.remove_all_async()
    return MessageResponse(messages=["All cache cleared"])
