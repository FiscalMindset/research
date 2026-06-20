"""FastAPI application factory + lifespan."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import blindfold, chat, models, observability, security
from app.config import settings
from app.models.registry import registry
from app.observability.store import store
from app.security.vault import vault

logging.basicConfig(level=logging.INFO)
log = structlog.get_logger("aurora.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await store.connect()
    await vault.load()
    catalog = await registry.refresh()
    log.info("startup", models=[m["id"] for m in catalog])
    yield
    await store.close()


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(chat.router, prefix="/api", tags=["chat"])
    app.include_router(models.router, prefix="/api", tags=["models"])
    app.include_router(observability.router, prefix="/api", tags=["observability"])
    app.include_router(security.router, prefix="/api", tags=["security"])
    app.include_router(blindfold.router, prefix="/api", tags=["blindfold"])

    @app.get("/api/health")
    async def health() -> dict:
        return {"status": "ok", "app": settings.app_name}

    return app


app = create_app()
