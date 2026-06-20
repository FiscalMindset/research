"""ArXiv search tool (sync lib run in a thread)."""
from __future__ import annotations

import asyncio

import structlog

log = structlog.get_logger("aurora.tools.arxiv")


def _search_sync(query: str, max_results: int) -> list[dict]:
    import arxiv

    client = arxiv.Client(page_size=max_results, delay_seconds=0, num_retries=1)
    search = arxiv.Search(query=query, max_results=max_results,
                          sort_by=arxiv.SortCriterion.Relevance)
    out: list[dict] = []
    for r in client.results(search):
        out.append({
            "source": "arxiv",
            "title": r.title.strip(),
            "authors": [a.name for a in r.authors][:6],
            "summary": r.summary.strip().replace("\n", " "),
            "published": r.published.isoformat() if r.published else None,
            "url": r.entry_id,
            "categories": r.categories,
        })
    return out


async def search_arxiv(query: str, max_results: int = 5) -> list[dict]:
    try:
        return await asyncio.to_thread(_search_sync, query, max_results)
    except Exception as exc:  # noqa: BLE001
        log.warning("arxiv_search_failed", error=str(exc))
        return []
