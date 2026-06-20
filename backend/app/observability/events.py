"""In-process pub/sub for live observability events (fan-out to SSE clients)."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

import structlog

log = structlog.get_logger("aurora.events")


class EventBus:
    def __init__(self) -> None:
        # subscribers keyed by topic ("global" + per-trace-id)
        self._subs: dict[str, set[asyncio.Queue]] = defaultdict(set)

    def subscribe(self, topic: str = "global") -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self._subs[topic].add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue, topic: str = "global") -> None:
        self._subs[topic].discard(q)

    async def publish(self, event: dict[str, Any], topic: str = "global") -> None:
        # publish to the specific topic AND the global firehose
        targets = set(self._subs.get(topic, set())) | set(self._subs.get("global", set()))
        for q in targets:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                log.warning("event_queue_full_dropping", topic=topic)


bus = EventBus()
