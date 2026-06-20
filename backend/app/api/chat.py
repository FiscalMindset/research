"""Streaming chat endpoint (SSE).

The LangGraph run executes in a background task. As nodes stream tokens through the
tracer, observability events land on the EventBus; this endpoint forwards them to the
client as Server-Sent Events. The full pipeline (chat or research) streams live.
"""
from __future__ import annotations

import asyncio
import json
import uuid

import structlog
from fastapi import APIRouter
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.agents.graph import get_graph
from app.models.registry import registry
from app.observability.events import bus
from app.observability.store import store
from app.observability.tracer import tracer

log = structlog.get_logger("aurora.chat")
router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    model_id: str | None = None


async def _history_messages(session_id: str) -> list[BaseMessage]:
    rows = await store.get_history(session_id, limit=20)
    out: list[BaseMessage] = []
    for r in rows:
        if r["role"] == "user":
            out.append(HumanMessage(content=r["content"]))
        elif r["role"] == "assistant":
            out.append(AIMessage(content=r["content"]))
    return out


@router.post("/chat")
async def chat_stream(req: ChatRequest):
    model_id = req.model_id or registry.default_id()
    trace_id = f"trace_{uuid.uuid4().hex[:12]}"
    queue = bus.subscribe(trace_id)

    async def run_graph() -> None:
        try:
            history = await _history_messages(req.session_id)
            messages = [*history, HumanMessage(content=req.message)]
            state = {
                "messages": messages,
                "user_input": req.message,
                "session_id": req.session_id,
                "model_id": model_id,
                "trace_id": trace_id,
            }
            async with tracer.trace(
                req.session_id, req.message, model_id, trace_id=trace_id
            ) as t:
                result = await get_graph().ainvoke(state)
                await t.set_output(result.get("answer", ""))
        except Exception as exc:  # noqa: BLE001
            log.error("graph_run_failed", error=str(exc))
            await bus.publish(
                {"type": "error", "trace_id": trace_id, "message": str(exc)},
                topic=trace_id,
            )
            await bus.publish({"type": "trace_end", "trace_id": trace_id, "status": "error"},
                              topic=trace_id)

    async def event_source():
        task = asyncio.create_task(run_graph())
        try:
            # tell the client its trace id first
            yield {"event": "meta", "data": json.dumps({"trace_id": trace_id, "model_id": model_id})}
            while True:
                event = await queue.get()
                yield {"event": event.get("type", "message"), "data": json.dumps(event)}
                if event.get("type") == "trace_end":
                    break
        finally:
            bus.unsubscribe(queue, trace_id)
            if not task.done():
                await task

    return EventSourceResponse(event_source())
