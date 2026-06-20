"""Shared helpers for graph nodes: stream a model call through the tracer."""
from __future__ import annotations

from langchain_core.messages import AIMessageChunk, BaseMessage

from app.config import settings
from app.models.cli_base import cli_usage
from app.models.registry import registry
from app.observability.events import bus
from app.observability.tracer import current_trace
from app.security import exposure


async def stream_call(
    name: str,
    messages: list[BaseMessage],
    model_id: str,
    kind: str = "model",
    max_tokens: int | None = None,
) -> str:
    """Run a streaming model call inside a tracer span; return the full text.

    Tokens are emitted to the observability layer + live event bus automatically.
    `name` labels the span (e.g. 'chat', 'planner', 'ideator') so the UI can show
    which phase produced which tokens.
    """
    provider = model_id.split(":", 1)[0]
    # per-call output cap (Ollama + Groq) so intermediate steps stay short and fast
    model = registry.get(model_id, num_predict=max_tokens if provider in ("ollama", "groq") else None)
    trace = current_trace.get()
    parts: list[str] = []

    if trace is None:
        # No active trace (e.g. direct call) — just stream without observability.
        async for chunk in model.astream(messages):
            parts.append(_text(chunk))
        return "".join(parts)

    async with trace.span(name, kind=kind, model_name=model_id, input_data=_preview(messages)) as sp:
        # BLINDFORD BOUNDARY: scan the prompt about to be sent INTO the model.
        # provider=claude/opencode => cloud => any secret here is a critical exposure.
        if settings.scan_enabled:
            prompt_text = "\n".join(_msg_text(m) for m in messages)
            await exposure.inspect(prompt_text, sink="model_input", provider=provider,
                                   trace_id=trace.id, span_id=sp.id)
        cli_usage.set(None)
        async for chunk in model.astream(messages):
            piece = _text(chunk)
            if piece:
                parts.append(piece)
                await sp.token(piece)
        text = "".join(parts)
        # scan what the model produced (it may have echoed a secret)
        if settings.scan_enabled:
            await exposure.inspect(text, sink="model_output", provider=provider,
                                   trace_id=trace.id, span_id=sp.id)
        # surface CLI model usage/cost if the adapter captured it
        usage = cli_usage.get()
        if usage:
            await bus.publish(
                {"type": "usage", "trace_id": trace.id, "span_id": sp.id,
                 "node": name, **usage},
                topic=trace.id,
            )
        await sp.set_output(text)
    return text


def _msg_text(m: BaseMessage) -> str:
    c = getattr(m, "content", "")
    return c if isinstance(c, str) else str(c)


def _text(chunk: AIMessageChunk | BaseMessage) -> str:
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    # content can be a list of blocks in some providers
    if isinstance(content, list):
        return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return str(content)


def _preview(messages: list[BaseMessage], limit: int = 500) -> str:
    last = messages[-1].content if messages else ""
    s = last if isinstance(last, str) else str(last)
    return s[:limit]
