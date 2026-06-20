"""Async SQLite persistence for the observability layer.

Schema (hierarchical run records):
  traces   -> one per chat request
  spans    -> one per graph node / model call within a trace
  tokens   -> one per streamed token within a span
  messages -> conversation messages (user/assistant) per trace

Everything the user asks and gets, plus every token, is captured here.
"""
from __future__ import annotations

import json
import time
from typing import Any

import aiosqlite

from app.config import settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
    id            TEXT PRIMARY KEY,
    session_id    TEXT,
    user_input    TEXT,
    final_output  TEXT,
    model_name    TEXT,
    status        TEXT DEFAULT 'running',
    created_at    REAL,
    ended_at      REAL,
    duration_ms   REAL,
    metadata      TEXT
);
CREATE TABLE IF NOT EXISTS spans (
    id            TEXT PRIMARY KEY,
    trace_id      TEXT,
    parent_id     TEXT,
    name          TEXT,
    kind          TEXT,            -- node | model | tool
    model_name    TEXT,
    input         TEXT,
    output        TEXT,
    status        TEXT DEFAULT 'running',
    created_at    REAL,
    ended_at      REAL,
    duration_ms   REAL,
    token_count   INTEGER DEFAULT 0,
    metadata      TEXT,
    FOREIGN KEY (trace_id) REFERENCES traces(id)
);
CREATE TABLE IF NOT EXISTS tokens (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    span_id       TEXT,
    trace_id      TEXT,
    idx           INTEGER,
    text          TEXT,
    dt_ms         REAL,            -- ms since previous token
    elapsed_ms    REAL,            -- ms since span start
    created_at    REAL,
    analysis      TEXT             -- json: per-token analysis
);
CREATE TABLE IF NOT EXISTS messages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id      TEXT,
    session_id    TEXT,
    role          TEXT,
    content       TEXT,
    created_at    REAL
);
CREATE TABLE IF NOT EXISTS vault_items (
    id            TEXT PRIMARY KEY,
    name          TEXT,
    provider      TEXT,            -- github | openai | aws | custom ...
    fingerprint   TEXT,            -- sha256 of secret value (never the value)
    masked        TEXT,            -- e.g. ghp_****abcd
    secret_enc    TEXT,            -- Fernet-encrypted secret (local key, never cloud)
    created_at    REAL,
    meta          TEXT
);
CREATE TABLE IF NOT EXISTS exposures (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id      TEXT,
    span_id       TEXT,
    sink          TEXT,            -- model_input | model_output | tool_input | tool_output | persisted | chat_input
    provider      TEXT,            -- ollama | claude | opencode | github | n/a
    location      TEXT,            -- local | cloud
    severity      TEXT,            -- info | warning | critical
    kind          TEXT,            -- detected secret kind (github_pat, openai_key, generic_high_entropy, vault_match)
    masked        TEXT,
    fingerprint   TEXT,            -- matches vault_items.fingerprint when it's a managed secret
    vault_id      TEXT,            -- set if this is a known managed credential leak
    context       TEXT,            -- short redacted surrounding text
    created_at    REAL
);
CREATE INDEX IF NOT EXISTS idx_spans_trace ON spans(trace_id);
CREATE INDEX IF NOT EXISTS idx_tokens_span ON tokens(span_id);
CREATE INDEX IF NOT EXISTS idx_tokens_trace ON tokens(trace_id);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
CREATE INDEX IF NOT EXISTS idx_exposures_trace ON exposures(trace_id);
"""


def _dumps(obj: Any) -> str:
    try:
        return json.dumps(obj, default=str)
    except Exception:
        return json.dumps(str(obj))


class Store:
    """Thin async wrapper over aiosqlite with a single shared connection."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or settings.db_path
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._db = await aiosqlite.connect(self.db_path)
        self._db.row_factory = aiosqlite.Row
        await self._db.executescript(_SCHEMA)
        await self._db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None

    @property
    def db(self) -> aiosqlite.Connection:
        if self._db is None:
            raise RuntimeError("Store not connected. Call connect() first.")
        return self._db

    # --- traces ---
    async def create_trace(
        self, trace_id: str, session_id: str, user_input: str, model_name: str,
        metadata: dict | None = None,
    ) -> None:
        await self.db.execute(
            "INSERT INTO traces (id, session_id, user_input, model_name, status, created_at, metadata)"
            " VALUES (?,?,?,?,?,?,?)",
            (trace_id, session_id, user_input, model_name, "running", time.time(), _dumps(metadata or {})),
        )
        await self.db.commit()

    async def end_trace(self, trace_id: str, final_output: str, status: str = "ok") -> None:
        now = time.time()
        await self.db.execute(
            "UPDATE traces SET final_output=?, status=?, ended_at=?, "
            "duration_ms=(?-created_at)*1000 WHERE id=?",
            (final_output, status, now, now, trace_id),
        )
        await self.db.commit()

    # --- spans ---
    async def create_span(
        self, span_id: str, trace_id: str, name: str, kind: str,
        parent_id: str | None = None, model_name: str | None = None,
        input_data: Any = None, metadata: dict | None = None,
    ) -> None:
        await self.db.execute(
            "INSERT INTO spans (id, trace_id, parent_id, name, kind, model_name, input, status,"
            " created_at, metadata) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (span_id, trace_id, parent_id, name, kind, model_name, _dumps(input_data),
             "running", time.time(), _dumps(metadata or {})),
        )
        await self.db.commit()

    async def end_span(
        self, span_id: str, output: Any = None, token_count: int = 0, status: str = "ok",
    ) -> None:
        now = time.time()
        await self.db.execute(
            "UPDATE spans SET output=?, token_count=?, status=?, ended_at=?, "
            "duration_ms=(?-created_at)*1000 WHERE id=?",
            (_dumps(output), token_count, status, now, now, span_id),
        )
        await self.db.commit()

    # --- tokens ---
    async def add_token(
        self, span_id: str, trace_id: str, idx: int, text: str,
        dt_ms: float, elapsed_ms: float, analysis: dict | None = None,
    ) -> None:
        await self.db.execute(
            "INSERT INTO tokens (span_id, trace_id, idx, text, dt_ms, elapsed_ms, created_at, analysis)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (span_id, trace_id, idx, text, dt_ms, elapsed_ms, time.time(), _dumps(analysis or {})),
        )
        # tokens are high-volume: commit lazily handled by caller batching if needed
        await self.db.commit()

    async def redact_tokens(self, span_id: str, indices: list[int], placeholder: str = "·") -> None:
        """Overwrite the text of specific token rows (idx values) for a span."""
        if not indices:
            return
        qmarks = ",".join("?" for _ in indices)
        await self.db.execute(
            f"UPDATE tokens SET text=? WHERE span_id=? AND idx IN ({qmarks})",
            (placeholder, span_id, *indices),
        )
        await self.db.commit()

    # --- messages ---
    async def add_message(self, trace_id: str, session_id: str, role: str, content: str) -> None:
        await self.db.execute(
            "INSERT INTO messages (trace_id, session_id, role, content, created_at) VALUES (?,?,?,?,?)",
            (trace_id, session_id, role, content, time.time()),
        )
        await self.db.commit()

    # --- reads ---
    async def get_trace(self, trace_id: str) -> dict | None:
        cur = await self.db.execute("SELECT * FROM traces WHERE id=?", (trace_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def list_traces(self, limit: int = 50, session_id: str | None = None) -> list[dict]:
        if session_id:
            cur = await self.db.execute(
                "SELECT * FROM traces WHERE session_id=? ORDER BY created_at DESC LIMIT ?",
                (session_id, limit),
            )
        else:
            cur = await self.db.execute(
                "SELECT * FROM traces ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        return [dict(r) for r in await cur.fetchall()]

    async def get_spans(self, trace_id: str) -> list[dict]:
        cur = await self.db.execute(
            "SELECT * FROM spans WHERE trace_id=? ORDER BY created_at ASC", (trace_id,)
        )
        return [dict(r) for r in await cur.fetchall()]

    async def get_tokens(self, span_id: str) -> list[dict]:
        cur = await self.db.execute(
            "SELECT * FROM tokens WHERE span_id=? ORDER BY idx ASC", (span_id,)
        )
        return [dict(r) for r in await cur.fetchall()]

    async def get_history(self, session_id: str, limit: int = 50) -> list[dict]:
        cur = await self.db.execute(
            "SELECT role, content, created_at FROM messages WHERE session_id=? "
            "ORDER BY created_at ASC LIMIT ?",
            (session_id, limit),
        )
        return [dict(r) for r in await cur.fetchall()]

    # --- vault ---
    async def add_vault_item(self, item: dict) -> None:
        await self.db.execute(
            "INSERT INTO vault_items (id, name, provider, fingerprint, masked, secret_enc,"
            " created_at, meta) VALUES (?,?,?,?,?,?,?,?)",
            (item["id"], item["name"], item["provider"], item["fingerprint"],
             item["masked"], item["secret_enc"], time.time(), _dumps(item.get("meta", {}))),
        )
        await self.db.commit()

    async def list_vault_items(self) -> list[dict]:
        cur = await self.db.execute(
            "SELECT id, name, provider, fingerprint, masked, created_at FROM vault_items"
            " ORDER BY created_at DESC"
        )
        return [dict(r) for r in await cur.fetchall()]

    async def get_vault_items_full(self) -> list[dict]:
        cur = await self.db.execute("SELECT * FROM vault_items")
        return [dict(r) for r in await cur.fetchall()]

    async def delete_vault_item(self, item_id: str) -> None:
        await self.db.execute("DELETE FROM vault_items WHERE id=?", (item_id,))
        await self.db.commit()

    # --- exposures ---
    async def add_exposure(self, exp: dict) -> None:
        await self.db.execute(
            "INSERT INTO exposures (trace_id, span_id, sink, provider, location, severity,"
            " kind, masked, fingerprint, vault_id, context, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (exp.get("trace_id"), exp.get("span_id"), exp.get("sink"), exp.get("provider"),
             exp.get("location"), exp.get("severity"), exp.get("kind"), exp.get("masked"),
             exp.get("fingerprint"), exp.get("vault_id"), exp.get("context"), time.time()),
        )
        await self.db.commit()

    async def list_exposures(self, limit: int = 100, trace_id: str | None = None) -> list[dict]:
        if trace_id:
            cur = await self.db.execute(
                "SELECT * FROM exposures WHERE trace_id=? ORDER BY created_at DESC LIMIT ?",
                (trace_id, limit),
            )
        else:
            cur = await self.db.execute(
                "SELECT * FROM exposures ORDER BY created_at DESC LIMIT ?", (limit,)
            )
        return [dict(r) for r in await cur.fetchall()]

    async def exposure_summary(self) -> dict:
        cur = await self.db.execute(
            "SELECT severity, COUNT(*) AS c FROM exposures GROUP BY severity"
        )
        by_sev = {r["severity"]: r["c"] for r in await cur.fetchall()}
        cur = await self.db.execute(
            "SELECT location, COUNT(*) AS c FROM exposures GROUP BY location"
        )
        by_loc = {r["location"]: r["c"] for r in await cur.fetchall()}
        cur = await self.db.execute("SELECT COUNT(*) AS c FROM exposures")
        total = (await cur.fetchone())["c"]
        return {"total": total, "by_severity": by_sev, "by_location": by_loc}

    async def stats(self) -> dict:
        out: dict[str, Any] = {}
        for table in ("traces", "spans", "tokens", "messages"):
            cur = await self.db.execute(f"SELECT COUNT(*) AS c FROM {table}")
            row = await cur.fetchone()
            out[table] = row["c"] if row else 0
        cur = await self.db.execute("SELECT AVG(duration_ms) AS a FROM traces WHERE duration_ms IS NOT NULL")
        row = await cur.fetchone()
        out["avg_trace_ms"] = round(row["a"], 1) if row and row["a"] else 0
        return out


# Module-level singleton
store = Store()
