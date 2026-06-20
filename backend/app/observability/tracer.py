"""Tracer — the single chokepoint every model/graph step flows through.

Responsibilities:
  - create/end traces and spans in the SQLite store
  - run per-token analysis and persist TokenEvents
  - publish live events to the EventBus (SSE dashboards)
  - mirror to Langfuse when enabled (guarded, optional)

Usage:
    async with tracer.trace(session_id, user_input, model) as t:
        async with t.span("model", kind="model", model_name=model) as s:
            async for chunk in model.astream(...):
                await s.token(chunk)
            await s.set_output(text)
        await t.set_output(text)
"""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Any

import structlog

from app.config import settings
from app.observability.events import bus
from app.observability.store import store
from app.observability.token_analyzer import TokenAnalyzer
from app.security import exposure, scanner

log = structlog.get_logger("aurora.tracer")


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class _Span:
    def __init__(self, span_id: str, trace_id: str, name: str, kind: str, model_name: str | None):
        self.id = span_id
        self.trace_id = trace_id
        self.name = name
        self.kind = kind
        self.model_name = model_name
        self.analyzer = TokenAnalyzer(span_id=span_id)
        self._output: Any = None

    async def token(self, text: str) -> dict:
        if not text:
            return {}
        analysis = self.analyzer.analyze(text)
        if settings.capture_tokens:
            await store.add_token(
                span_id=self.id, trace_id=self.trace_id, idx=analysis["idx"],
                text=text, dt_ms=analysis["dt_ms"], elapsed_ms=analysis["elapsed_ms"],
                analysis=analysis,
            )
        await bus.publish(
            {"type": "token", "trace_id": self.trace_id, "span_id": self.id,
             "text": text, **analysis},
            topic=self.trace_id,
        )
        return analysis

    async def set_output(self, output: Any) -> None:
        self._output = output

    def summary(self) -> dict:
        return self.analyzer.summary()

    def secret_token_indices(self) -> list[int]:
        """Reconstruct the full stream, scan it, and return 1-based idx of tokens that
        overlap any detected secret span (for token-level redaction in storage)."""
        texts = self.analyzer._texts
        if not texts:
            return []
        full = "".join(texts)
        findings = scanner.scan(full)
        if not findings:
            return []
        spans = [(f.start, f.end) for f in findings]
        indices: list[int] = []
        pos = 0
        for i, t in enumerate(texts, start=1):
            tok_start, tok_end = pos, pos + len(t)
            pos = tok_end
            if any(tok_start < e and s < tok_end for s, e in spans):
                indices.append(i)
        return indices


class _Trace:
    def __init__(self, trace_id: str, session_id: str, model_name: str):
        self.id = trace_id
        self.session_id = session_id
        self.model_name = model_name
        self._output: Any = None

    @asynccontextmanager
    async def span(self, name: str, kind: str = "node", model_name: str | None = None,
                   input_data: Any = None, parent_id: str | None = None):
        span_id = _id("span")
        await store.create_span(
            span_id=span_id, trace_id=self.id, name=name, kind=kind,
            parent_id=parent_id, model_name=model_name or self.model_name,
            input_data=input_data,
        )
        await bus.publish(
            {"type": "span_start", "trace_id": self.id, "span_id": span_id,
             "name": name, "kind": kind, "model": model_name or self.model_name},
            topic=self.id,
        )
        sp = _Span(span_id, self.id, name, kind, model_name or self.model_name)
        status = "ok"
        try:
            yield sp
        except Exception as exc:  # noqa: BLE001
            status = "error"
            log.error("span_error", span=name, error=str(exc))
            raise
        finally:
            summary = sp.summary()
            safe_output = sp._output
            if isinstance(safe_output, str):
                safe_output = await exposure.guard_persist(safe_output)
            await store.end_span(
                span_id=span_id, output=safe_output,
                token_count=summary.get("count", 0), status=status,
            )
            # token-level redaction: scrub any persisted token rows that compose a secret
            if settings.redact_secrets_in_storage:
                try:
                    idxs = sp.secret_token_indices()
                    if idxs:
                        await store.redact_tokens(span_id, idxs)
                except Exception as exc:  # noqa: BLE001
                    log.warning("token_redaction_failed", error=str(exc))
            if kind == "model" and isinstance(safe_output, str):
                from app.observability import langfuse_bridge
                langfuse_bridge.record_generation(
                    name=name, model=model_name or self.model_name,
                    input_text="", output_text=safe_output, trace_id=self.id,
                )
            await bus.publish(
                {"type": "span_end", "trace_id": self.id, "span_id": span_id,
                 "name": name, "status": status, "summary": summary},
                topic=self.id,
            )

    async def set_output(self, output: Any) -> None:
        self._output = output


class Tracer:
    @asynccontextmanager
    async def trace(self, session_id: str, user_input: str, model_name: str,
                    metadata: dict | None = None, trace_id: str | None = None):
        trace_id = trace_id or _id("trace")
        # scan what the user submitted, then redact before persistence
        if settings.scan_enabled:
            await exposure.inspect(user_input, sink="chat_input", provider=None,
                                   trace_id=trace_id)
        safe_input = await exposure.guard_persist(user_input)
        await store.create_trace(
            trace_id=trace_id, session_id=session_id, user_input=safe_input,
            model_name=model_name, metadata=metadata,
        )
        await store.add_message(trace_id, session_id, "user", safe_input)
        await bus.publish(
            {"type": "trace_start", "trace_id": trace_id, "session_id": session_id,
             "user_input": user_input, "model": model_name},
            topic=trace_id,
        )
        t = _Trace(trace_id, session_id, model_name)
        token = current_trace.set(t)
        status = "ok"
        try:
            yield t
        except Exception as exc:  # noqa: BLE001
            status = "error"
            log.error("trace_error", error=str(exc))
            raise
        finally:
            final = t._output if t._output is not None else ""
            safe_final = await exposure.guard_persist(str(final))
            await store.end_trace(trace_id, safe_final, status=status)
            if final:
                await store.add_message(trace_id, session_id, "assistant", safe_final)
            await bus.publish(
                {"type": "trace_end", "trace_id": trace_id, "status": status},
                topic=trace_id,
            )
            current_trace.reset(token)


tracer = Tracer()

# Active trace for the current async context (set inside Tracer.trace()).
current_trace: ContextVar[_Trace | None] = ContextVar("current_trace", default=None)
