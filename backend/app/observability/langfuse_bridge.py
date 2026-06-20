"""Best-effort Langfuse (self-hosted) mirror.

Disabled by default. When LANGFUSE_ENABLED=true and keys/host are set, model spans are
mirrored as Langfuse generations. Everything is wrapped so a Langfuse outage or version
mismatch can never break the chat path.

NOTE: wired against langfuse v4 (OTel-based `start_observation`). Verify once a local
Langfuse instance is running (see AGENT_CONTEXT/ROADMAP.md, Phase 3).
"""
from __future__ import annotations

import structlog

from app.config import settings

log = structlog.get_logger("aurora.langfuse")

_client = None
_init_tried = False


def _get_client():
    global _client, _init_tried
    if _init_tried:
        return _client
    _init_tried = True
    if not settings.langfuse_enabled:
        return None
    try:
        from langfuse import Langfuse

        _client = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
        log.info("langfuse_enabled", host=settings.langfuse_host)
    except Exception as exc:  # noqa: BLE001
        log.warning("langfuse_init_failed", error=str(exc))
        _client = None
    return _client


def record_generation(
    name: str, model: str, input_text: str, output_text: str,
    trace_id: str | None = None, metadata: dict | None = None,
) -> None:
    client = _get_client()
    if client is None:
        return
    try:
        obs = client.start_observation(
            as_type="generation", name=name, model=model,
            input=input_text, metadata={**(metadata or {}), "aurora_trace": trace_id},
        )
        obs.update(output=output_text)
        obs.end()
    except Exception as exc:  # noqa: BLE001
        log.warning("langfuse_record_failed", error=str(exc))
