"""Encrypted credential vault.

Blindford-aligned principles:
  - Secrets are encrypted at rest with a LOCAL Fernet key (backend/data/vault.key).
  - The raw secret value is NEVER returned by any list/read API and NEVER sent to a cloud
    model. It is only decrypted in-process when a tool genuinely needs it (e.g. GitHub call).
  - Every stored secret has a fingerprint (sha256) and a literal-value matcher so the
    exposure detector can flag if that exact secret ever appears in any boundary-crossing text.
"""
from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import structlog
from cryptography.fernet import Fernet

from app.config import DATA_DIR
from app.observability.store import store
from app.security.scanner import mask

log = structlog.get_logger("aurora.vault")

_KEY_PATH = Path(DATA_DIR) / "vault.key"


def _load_key() -> bytes:
    if _KEY_PATH.exists():
        return _KEY_PATH.read_bytes()
    key = Fernet.generate_key()
    _KEY_PATH.write_bytes(key)
    _KEY_PATH.chmod(0o600)
    log.info("vault_key_created", path=str(_KEY_PATH))
    return key


def fingerprint(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class Vault:
    def __init__(self) -> None:
        self._fernet = Fernet(_load_key())
        # in-memory index of fingerprint/value -> item meta for fast exposure matching
        self._index: dict[str, dict] = {}  # fingerprint -> {id, name, provider, value}

    async def load(self) -> None:
        """Populate the in-memory matcher index from the encrypted store."""
        self._index.clear()
        for row in await store.get_vault_items_full():
            try:
                value = self._fernet.decrypt(row["secret_enc"].encode()).decode()
            except Exception:  # noqa: BLE001
                continue
            self._index[row["fingerprint"]] = {
                "id": row["id"], "name": row["name"], "provider": row["provider"],
                "value": value, "masked": row["masked"],
            }

    async def add(self, name: str, provider: str, secret: str, meta: dict | None = None) -> dict:
        item_id = f"vault_{uuid.uuid4().hex[:10]}"
        fp = fingerprint(secret)
        masked = mask(secret)
        enc = self._fernet.encrypt(secret.encode()).decode()
        await store.add_vault_item({
            "id": item_id, "name": name, "provider": provider, "fingerprint": fp,
            "masked": masked, "secret_enc": enc, "meta": meta or {},
        })
        self._index[fp] = {"id": item_id, "name": name, "provider": provider,
                           "value": secret, "masked": masked}
        log.info("vault_add", provider=provider, name=name, masked=masked)
        return {"id": item_id, "name": name, "provider": provider, "masked": masked,
                "fingerprint": fp}

    async def list(self) -> list[dict]:
        return await store.list_vault_items()

    async def delete(self, item_id: str) -> None:
        await store.delete_vault_item(item_id)
        for fp, v in list(self._index.items()):
            if v["id"] == item_id:
                del self._index[fp]

    def get_secret(self, provider: str | None = None, item_id: str | None = None) -> str | None:
        """Decrypt-on-use. Returns the raw secret for an in-process tool call only."""
        for v in self._index.values():
            if item_id and v["id"] == item_id:
                return v["value"]
            if provider and v["provider"] == provider:
                return v["value"]
        return None

    def get_item(self, provider: str | None = None, item_id: str | None = None) -> dict | None:
        for v in self._index.values():
            if item_id and v["id"] == item_id:
                return v
            if provider and v["provider"] == provider:
                return v
        return None

    def match(self, text: str) -> list[dict]:
        """Return managed secrets whose literal value appears in `text` (definitive leak)."""
        if not text:
            return []
        hits = []
        for fp, v in self._index.items():
            val = v["value"]
            if val and len(val) >= 8 and val in text:
                hits.append({"vault_id": v["id"], "name": v["name"], "provider": v["provider"],
                             "fingerprint": fp, "masked": v["masked"]})
        return hits


vault = Vault()
