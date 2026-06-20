"""Model catalog endpoints."""
from __future__ import annotations

from fastapi import APIRouter

from app.models.registry import registry

router = APIRouter()


@router.get("/models")
async def list_models() -> dict:
    catalog = registry.catalog() or await registry.refresh()
    return {"default": registry.default_id(), "models": catalog}


@router.post("/models/refresh")
async def refresh_models() -> dict:
    catalog = await registry.refresh()
    return {"default": registry.default_id(), "models": catalog}
