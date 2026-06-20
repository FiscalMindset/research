"""Web search tool via DuckDuckGo (ddgs), sync lib run in a thread."""
from __future__ import annotations

import asyncio

import structlog

log = structlog.get_logger("aurora.tools.web")


def _search_sync(query: str, max_results: int) -> list[dict]:
    from ddgs import DDGS

    out: list[dict] = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            out.append({
                "source": "web",
                "title": r.get("title", ""),
                "summary": r.get("body", ""),
                "url": r.get("href", ""),
            })
    return out


async def search_web(query: str, max_results: int = 5) -> list[dict]:
    try:
        return await asyncio.to_thread(_search_sync, query, max_results)
    except Exception as exc:  # noqa: BLE001
        log.warning("web_search_failed", error=str(exc))
        return []
