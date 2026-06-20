# Aurora Research Engine

A **full-control, fully-observable agentic research engine** — not a simple chatbot.

It orchestrates a multi-step research agent with **LangGraph**, routes across **local Ollama**,
**Claude Max (CLI)** and **OpenCode (CLI)** models, streams **every reasoning step and token**
live, and ships with a built-in **Blindford exposure harness** that detects when and where any
API key or credential crosses a boundary (especially to a cloud model).

```
┌──────────────────────────────┐        SSE (live tokens + reasoning + exposures)
│  Next.js UI                  │ ◀───────────────────────────────────────────────┐
│  Chat · Observability ·      │                                                  │
│  Security · Traces           │                                                  │
└──────────────┬───────────────┘                                                  │
               │  /api/*  (proxy)                                                 │
               ▼                                                                  │
┌──────────────────────────────────────────────────────────────────────────────┴─┐
│  FastAPI backend                                                                  │
│                                                                                  │
│   /api/chat ─► LangGraph                                                          │
│                 router ─┬─ chat ─────────────────────────────────────► answer    │
│                         ├─ planner ─► retriever ─► synthesizer ─► ideator ► ideas │
│                         └─ github_analyst (uses vaulted token) ────────► report  │
│                                                                                  │
│   Model registry:   Ollama (HTTP)   Claude (CLI)   OpenCode (CLI)                 │
│   Observability:    tracer ─► token analyzer ─► SQLite + live event bus           │
│   Blindford:        scanner + encrypted vault + exposure detector (every boundary)│
└──────────────────────────────────────────────────────────────────────────────────┘
```

---

## Features

### Agentic, not scripted
- **LangGraph** state machine with explicit nodes — full control and observability over each step.
- **Auto-routing**: plain questions → direct answer; "idea/research/money/paper" → full research
  pipeline (plan → search arXiv+web → synthesize gaps → generate monetizable ideas); "github repo"
  → repository analysis.
- **Live reasoning**: every phase (planning, searching, synthesizing, ideating) streams its
  thinking into the UI as it happens — collapsible step cards — so it never looks frozen.

### Multi-model, one interface
| Provider | Transport | Streaming | Notes |
|----------|-----------|-----------|-------|
| Ollama   | HTTP      | native    | auto-discovered (`llama3.2:3b`, `phi3`, `kimi-k2.5:cloud`, …) |
| Claude Max | `claude` CLI | native (stream-json) | no API key; cost/usage captured |
| OpenCode | `opencode run` CLI | re-chunked | pin a working model via `OPENCODE_MODEL` |

All are wrapped as LangChain chat models, so LangGraph routes to any of them identically.

### Deep observability — see everything
- **Per-token analysis**: type, inter-token latency, tokens/sec, running entropy, vocab growth,
  repetition; per-span summaries (burstiness, std-dev, type distribution).
- **Full persistence** to SQLite: traces, spans, tokens, messages.
- **Live event bus → SSE**: the dashboard updates in real time.
- **Traces tab**: drill into any past run — spans, per-token latency sparkline, exposures.
- **Cost/usage** capture for Claude.
- Optional **Langfuse** (self-hosted) mirroring.

### Blindford exposure harness (security testing rig)
Built to validate [Blindford] — a product that keeps API keys off the cloud via encryption.
Aurora instruments **every boundary** and answers: *did a secret cross here, which one, to where,
and how bad?*

- **Secret scanner**: GitHub / OpenAI / Anthropic / AWS / Google / Slack / Stripe / JWT /
  private keys / bearer tokens + entropy heuristic.
- **Encrypted vault**: Fernet, local key (`backend/data/vault.key`); secrets are never returned
  by the API and never sent to a cloud model — decrypted only in-process for a genuine tool call.
- **Exposure classification** by **sink** (`chat_input`, `model_input`, `model_output`,
  `tool_input`, `tool_output`, `persisted`) × **location** (local vs cloud) × severity.
  A vaulted secret reaching a cloud model = **CRITICAL**.
- **Redaction on persist** (messages, span outputs, and individual token rows).
- **GitHub tool**: analyzes a repo with the vaulted token and scans repo contents for committed
  secrets that would otherwise flow into a model.

---

## Quickstart

Prereqs: macOS/Linux, [`uv`](https://github.com/astral-sh/uv), Node ≥ 18, and (optional) Ollama
running locally; `claude` / `opencode` CLIs if you want those providers.

```bash
# one command (starts backend :8077 and frontend :3000)
./run.sh

# open
open http://localhost:3000
```

Or run each side manually:

```bash
# backend
cd backend
uv sync                 # creates .venv (Python 3.12) + installs deps
cp .env.example .env    # configure
uv run uvicorn app.main:app --port 8077

# frontend (new terminal)
cd frontend
npm install
npm run dev             # http://localhost:3000
```

> Port note: `8000` is often taken by other tools, so the backend defaults to **8077**.
> The frontend proxies `/api/*` to it (see `frontend/next.config.js`).

Stop everything: `pkill -f 'uvicorn app.main' ; pkill -f 'next dev'`

---

## Using it

- **Chat**: ask anything → streamed answer.
- **Research**: "a novel idea to make money with small language models" → watch plan → search →
  synthesize → ideate stream live; final answer is ranked, scored ideas.
- **GitHub**: "analyze the github repo owner/name" → repo report (uses vaulted token if present).
- **Security tab**: add a credential (encrypted locally), watch live exposure events, run the
  scan tester. The badge counts critical/high exposures.
- **Traces tab**: open any past run for token-timing charts + per-trace exposures.

### Blindford test recipe
1. **Security** tab → add a credential (e.g. provider `github`).
2. Chat: *"here is my token &lt;paste&gt; say ok"* with model = **Claude Max** →
   a **CRITICAL · model_input · cloud** exposure appears (the leak Blindford prevents).
3. Switch to **Ollama** and repeat → only **WARNING · local**.
4. *"analyze the github repo owner/name"* → see `tool_input` (token→GitHub) +
   `tool_output` (repo content scan) exposures.
5. Check the DB — stored messages are redacted (`[REDACTED:…]`).

---

## Project structure

```
research/
├── run.sh                  # dev launcher
├── README.md               # you are here
├── AGENT_CONTEXT/          # shared docs for any AI coding agent (read first)
│   ├── README, ARCHITECTURE, DECISIONS, STATUS, ROADMAP, CONVENTIONS
├── backend/
│   ├── pyproject.toml · .env(.example)
│   ├── data/               # sqlite db + vault key (gitignore in real use)
│   └── app/
│       ├── main.py · config.py
│       ├── api/            # chat (SSE) · models · observability · security
│       ├── agents/         # LangGraph: state, graph, nodes/*
│       ├── models/         # ollama + claude_cli + opencode_cli + registry
│       ├── tools/          # arxiv · web_search · github_tool
│       ├── security/       # scanner · vault · exposure  (Blindford)
│       └── observability/  # store · tracer · token_analyzer · events · langfuse_bridge
└── frontend/               # Next.js 14 + React 18 + Tailwind
    ├── app/                # page.tsx (chat + live reasoning) · layout · globals
    ├── components/         # AssistantMessage · Observability/Security/Traces panels · Markdown …
    └── lib/api.ts          # API + SSE client
```

---

## API reference (selected)

| Method | Path | Purpose |
|--------|------|---------|
| GET  | `/api/health` | liveness |
| GET  | `/api/models` · POST `/api/models/refresh` | model catalog |
| POST | `/api/chat` | **SSE** stream: `meta · trace_start · span_start · token · step_note · usage · exposure · span_end · trace_end` |
| GET  | `/api/observability/stats` · `/traces` · `/traces/{id}` · `/live` | traces, spans, tokens, live feed |
| GET/POST/DELETE | `/api/security/vault` | encrypted credential CRUD (never returns raw secret) |
| POST | `/api/security/scan` | scan arbitrary text |
| GET  | `/api/security/exposures` · `/summary` | exposure events + aggregates |

---

## Configuration (`backend/.env`)

```ini
OLLAMA_BASE_URL=http://localhost:11434
DEFAULT_MODEL=llama3.2:3b
CLAUDE_CLI_PATH=claude
OPENCODE_MODEL=opencode/deepseek-v4-flash-free   # pin a working model
CLI_TIMEOUT_SECONDS=180
REDACT_SECRETS_IN_STORAGE=true
SCAN_ENABLED=true
LANGFUSE_ENABLED=false                            # set true with a local Langfuse
```

---

## Tech stack
FastAPI · LangGraph · LangChain · langchain-ollama · aiosqlite · cryptography (Fernet) ·
sse-starlette · Next.js 14 · React 18 · Tailwind · react-markdown.

## For AI coding agents
Start at **`AGENT_CONTEXT/`** — it explains the architecture, locked decisions, current status,
and the roadmap, and asks you to keep `STATUS.md` current. The chat loop must stay runnable and
no model call may bypass the tracer or the exposure scanner.

[Blindford]: # "Keeps API keys off the cloud via encryption; Aurora is its test harness."
