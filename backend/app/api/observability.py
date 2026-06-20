"""Observability endpoints — inspect everything: traces, spans, tokens, live feed."""
from __future__ import annotations

import json

from fastapi import APIRouter, Query
from sse_starlette.sse import EventSourceResponse

from app.observability.events import bus
from app.observability.store import store

router = APIRouter(prefix="/observability")


@router.get("/stats")
async def stats() -> dict:
    return await store.stats()


@router.get("/traces")
async def list_traces(limit: int = 50, session_id: str | None = None) -> dict:
    return {"traces": await store.list_traces(limit=limit, session_id=session_id)}


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str) -> dict:
    trace = await store.get_trace(trace_id)
    spans = await store.get_spans(trace_id)
    # attach per-span token timelines
    for sp in spans:
        sp["tokens"] = await store.get_tokens(sp["id"])
    return {"trace": trace, "spans": spans}


@router.get("/spans/{span_id}/tokens")
async def span_tokens(span_id: str) -> dict:
    return {"tokens": await store.get_tokens(span_id)}


@router.get("/history")
async def history(session_id: str = Query("default"), limit: int = 50) -> dict:
    return {"messages": await store.get_history(session_id, limit=limit)}


@router.get("/live")
async def live(topic: str = "global"):
    """Live firehose of all observability events (SSE)."""
    queue = bus.subscribe(topic)

    async def gen():
        try:
            while True:
                event = await queue.get()
                yield {"event": event.get("type", "message"), "data": json.dumps(event)}
        finally:
            bus.unsubscribe(queue, topic)

    return EventSourceResponse(gen())
