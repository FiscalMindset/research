"""Security + vault endpoints (Blindford harness)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.observability.store import store
from app.security import scanner
from app.security.vault import vault

router = APIRouter(prefix="/security")


# ---------------- vault ----------------
class VaultAdd(BaseModel):
    name: str
    provider: str  # github | openai | aws | custom ...
    secret: str


@router.post("/vault")
async def add_credential(body: VaultAdd) -> dict:
    if not body.secret.strip():
        raise HTTPException(400, "secret is empty")
    item = await vault.add(body.name, body.provider, body.secret)
    return {"ok": True, "item": item}  # never returns the raw secret


@router.get("/vault")
async def list_credentials() -> dict:
    return {"items": await vault.list()}


@router.delete("/vault/{item_id}")
async def delete_credential(item_id: str) -> dict:
    await vault.delete(item_id)
    return {"ok": True}


# ---------------- scanning ----------------
class ScanBody(BaseModel):
    text: str


@router.post("/scan")
async def scan_text(body: ScanBody) -> dict:
    findings = scanner.scan(body.text)
    matches = vault.match(body.text)
    return {
        "findings": [
            {"kind": f.kind, "severity": f.severity, "masked": f.masked,
             "start": f.start, "end": f.end}
            for f in findings
        ],
        "managed_matches": matches,
        "clean": not findings and not matches,
    }


# ---------------- exposures ----------------
@router.get("/exposures")
async def exposures(limit: int = 100, trace_id: str | None = None) -> dict:
    return {"exposures": await store.list_exposures(limit=limit, trace_id=trace_id)}


@router.get("/summary")
async def summary() -> dict:
    exp = await store.exposure_summary()
    items = await vault.list()
    return {"exposures": exp, "vault_count": len(items),
            "providers": sorted({i["provider"] for i in items})}
