# Architecture — Aurora Research Engine

## High-level flow

```
┌──────────────┐   SSE/WebSocket   ┌───────────────────────────────────────────┐
│  Next.js UI  │ <───────────────► │            FastAPI backend                 │
│ chat + dash  │                   │                                            │
└──────────────┘                   │  /api/chat  ──► LangGraph research graph   │
                                   │                    │                       │
                                   │                    ▼                       │
                                   │            Model Registry                  │
                                   │   ┌─────────┬──────────┬───────────────┐   │
                                   │   │ Ollama  │ Claude   │ OpenCode CLI  │   │
                                   │   │ (HTTP)  │ (CLI)    │ (CLI)         │   │
                                   │   └─────────┴──────────┴───────────────┘   │
                                   │                    │                       │
                                   │            Observability layer             │
                                   │   (tracer → token analyzer → SQLite +      │
                                   │    Langfuse)  every token captured         │
                                   └───────────────────────────────────────────┘
```

## Folder map

```
research/
├── AGENT_CONTEXT/            # ← you are here. Coordination docs for agents.
├── backend/
│   ├── .venv/               # uv-managed, Python 3.12
│   ├── pyproject.toml       # deps
│   ├── .env / .env.example  # config + secrets
│   ├── data/                # sqlite db, traces
│   └── app/
│       ├── main.py          # FastAPI app factory + startup
│       ├── config.py        # pydantic-settings; all config
│       ├── api/             # HTTP routes (thin controllers)
│       │   ├── chat.py            # streaming chat (SSE)
│       │   ├── models.py          # list/select models
│       │   └── observability.py   # traces, tokens, analytics
│       ├── models/          # LLM provider adapters (LangChain-compatible)
│       │   ├── registry.py        # name -> model instance
│       │   ├── ollama_model.py     # local models via langchain-ollama
│       │   ├── claude_cli.py       # Claude Max via `claude` CLI
│       │   └── opencode_cli.py     # OpenCode via `opencode run` CLI
│       ├── agents/          # LangGraph orchestration
│       │   ├── state.py           # graph state schema (TypedDict)
│       │   ├── graph.py           # builds + compiles the research graph
│       │   └── nodes/             # individual graph nodes
│       │       ├── router.py          # decide path (chat vs deep research)
│       │       ├── planner.py         # break problem into research steps
│       │       ├── retriever.py       # call tools (arxiv/web)
│       │       ├── synthesizer.py     # synthesize findings
│       │       └── ideator.py         # generate novel/monetizable ideas
│       ├── tools/           # agent tools
│       │   ├── arxiv_tool.py
│       │   ├── web_search.py
│       │   └── github_tool.py     # repo analysis using vaulted token (Blindford path)
│       ├── security/        # Blindford exposure harness (Phase 2)
│       │   ├── scanner.py         # regex + entropy secret detection
│       │   ├── vault.py           # Fernet-encrypted local credential vault
│       │   └── exposure.py        # classify exposures by sink + location + severity
│       └── observability/   # the "see everything" layer
│           ├── store.py           # SQLite persistence (async) incl. vault_items + exposures
│           ├── tracer.py          # span/run lifecycle, scanning chokepoint, Langfuse bridge
│           ├── token_analyzer.py  # per-token + aggregate analysis
│           ├── events.py          # in-process pub/sub for live SSE
│           └── langfuse_bridge.py # guarded Langfuse v4 mirror (optional)
└── frontend/                # Next.js + React + Tailwind
    └── (app router, streaming chat, observability dashboard)
```

## Key data structures

- **GraphState** (`agents/state.py`): messages, user_problem, plan, retrieved_docs,
  findings, ideas, model_name, trace_id, metadata.
- **Trace / Span / TokenEvent** (`observability/store.py`): hierarchical run records.
  Every model produces a stream of `TokenEvent`s with timing + analysis.

## Observability contract (do not break)

Every LLM invocation MUST:
1. Open a span via `tracer.span(...)`.
2. Stream tokens through `token_analyzer` (records index, text, dt_ms, cumulative stats).
3. Persist to SQLite and mirror to Langfuse.
4. Emit live events to the frontend over SSE so the dashboard updates in real time.

## Model adapter contract

Each adapter exposes a LangChain `BaseChatModel` interface supporting:
- `invoke()` and `stream()` (sync) / `ainvoke()` + `astream()` (async)
- Returns `AIMessage` / `AIMessageChunk`
- Sets `response_metadata` with model name, latency, token counts.

CLI-based models (Claude, OpenCode) shell out via `asyncio.create_subprocess_exec`
and stream stdout line/char chunks back as `AIMessageChunk`s. Claude uses native
streaming by parsing `--output-format stream-json` `content_block_delta` events.

## Blindford exposure harness (Phase 2)

Aurora doubles as an instrumentation harness to validate **Blindford** (a product that keeps
API keys off the cloud via encryption). Every piece of text that crosses a boundary is scanned:

```
chat_input ──► [scan] ──► model_input ──► [scan] ──► MODEL ──► model_output ──► [scan]
   (user)                  (THE cloud boundary)                 (echoed secrets?)
                tool_input ──► [scan] ──► TOOL (e.g. GitHub) ──► tool_output ──► [scan]
                persisted  ──► [redact before DB write]
```

- **Sink** = where the text is going; **location** = local (ollama, db) vs cloud (claude/opencode/github).
- A *managed* (vaulted) secret reaching a cloud model = **CRITICAL** — the exact event Blindford prevents.
- Vault secrets are encrypted at rest (local key), never returned by API, decrypted only in-process
  for a genuine tool call. Detected secrets are redacted before persistence.
- Exposures persist to the `exposures` table and stream live to the UI Security tab.

Chokepoints live in: `tracer.trace()` (chat_input + persist redaction), `agents/nodes/common.stream_call()`
(model_input/model_output), `tools/github_tool.analyze_repo()` (tool_input/tool_output),
`agents/nodes/retriever.py` (tool_output).
