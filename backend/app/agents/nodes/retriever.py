"""Retriever node — runs the planned queries against arxiv + web, in a tool span."""
from __future__ import annotations

import asyncio

from app.agents.state import GraphState
from app.observability.tracer import current_trace
from app.tools.arxiv_tool import search_arxiv
from app.tools.web_search import search_web


async def retriever(state: GraphState) -> dict:
    queries = state.get("plan", [state["user_input"]])[:2]  # cap queries for speed
    trace = current_trace.get()
    retrieved: list[dict] = []

    async def _do() -> None:
        # run all arxiv + web lookups concurrently instead of sequentially
        tasks = []
        for q in queries:
            tasks.append(search_arxiv(q, max_results=3))
            tasks.append(search_web(q, max_results=3))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, list):
                retrieved.extend(r)

    if trace is not None:
        from app.observability.events import bus
        async with trace.span("retriever", kind="tool", input_data=queries) as sp:
            await bus.publish(
                {"type": "step_note", "trace_id": trace.id, "span_id": sp.id,
                 "name": "retriever", "text": f"Searching arXiv + web for: {', '.join(queries)}"},
                topic=trace.id,
            )
            await _do()
            # scan retrieved web/paper content for secrets (tool_output)
            from app.security import exposure
            blob = "\n".join(f"{r.get('title','')} {r.get('summary','')}" for r in retrieved)
            await exposure.inspect(blob, sink="tool_output", provider="web",
                                   trace_id=trace.id, span_id=sp.id)
            titles = [r["title"] for r in retrieved][:8]
            note = (f"Found {len(retrieved)} sources:\n"
                    + "\n".join(f"• {t}" for t in titles)) if retrieved else "No sources found."
            await bus.publish(
                {"type": "step_note", "trace_id": trace.id, "span_id": sp.id,
                 "name": "retriever", "text": note},
                topic=trace.id,
            )
            await sp.set_output({"count": len(retrieved),
                                 "titles": [r["title"] for r in retrieved][:10]})
    else:
        await _do()

    # de-dup by title
    seen: set[str] = set()
    unique = []
    for r in retrieved:
        key = r.get("title", "").lower()
        if key and key not in seen:
            seen.add(key)
            unique.append(r)
    return {"retrieved": unique}
