# Conventions

## Python (backend)
- Python 3.12, async-first. Use `async def` for all I/O.
- Type hints everywhere. `pydantic` v2 models for data shapes.
- Settings via `pydantic-settings` in `app/config.py`. Never read env vars elsewhere.
- One responsibility per module. Routes are thin; logic lives in `agents/`, `models/`, `observability/`.
- Logging via `structlog`/stdlib logger named `aurora.<module>`.
- Format: `ruff` (line length 100). Imports sorted.

## Model adapters
- Subclass LangChain `BaseChatModel`. Implement `_stream` / `_astream` minimally.
- Always set `response_metadata = {"model": ..., "provider": ..., "latency_ms": ...}`.
- CLI adapters must never block the event loop — use `asyncio.create_subprocess_exec`.

## Observability
- Acquire a span before any model call; close it in `finally`.
- Emit `TokenEvent` for each chunk; never silently drop tokens.
- DB writes are async and batched where possible.

## Frontend (Next.js)
- App Router. Server Components by default; Client Components for streaming/interactivity.
- Tailwind for styling. Keep components small and composable.
- Consume SSE via `EventSource`/fetch streams. One hook per stream.

## Git / changes
- Update `AGENT_CONTEXT/STATUS.md` with every meaningful change.
- Keep the chat loop runnable at all times.
