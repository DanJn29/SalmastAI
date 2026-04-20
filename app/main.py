from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.telegram import router as telegram_router
from app.core.config import get_settings
from app.core.db import engine
from app.core.redis import close_redis_client


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await close_redis_client()
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        lifespan=lifespan,
    )
    app.include_router(health_router)
    app.include_router(telegram_router)
    return app


app = create_app()
