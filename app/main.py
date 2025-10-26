from fastapi import FastAPI, Depends
from contextlib import asynccontextmanager
from .core.cache import ICacheStore
from .schemas.responses import MessageResponse
from .dependencies.container import Container, resolve
from .dependencies.fastapi import skip_etag, get_container
from .application import AppBuilder


from .api.main import (
    android_app_v1,
    android_app_v2,
)
from .admin.main import admin_v1

# from .celeryapp.main import app as celeryapp


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # celeryapp.close()


app = AppBuilder(title="Drawfix RestApi").build()
app.mount(path="/v1", app=android_app_v1)
app.mount(path="/v2", app=android_app_v2)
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
