# Technical Decisions (locked)

These are agreed with the project owner. Do not reverse without explicit approval.

| # | Decision | Why |
|---|----------|-----|
| D1 | **Backend: FastAPI + async** | Most responsive; native SSE/WebSocket streaming; great for observability. |
| D2 | **Orchestration: LangGraph** (not bare LangChain chains) | Explicit graph = full control + observability over each step. |
| D3 | **Python 3.12 via `uv`** (system is 3.14) | 3.14 too new for ML deps; uv pins 3.12 in `backend/.venv`. |
| D4 | **Frontend: Next.js + React + Tailwind** | Beautiful, controllable, real-time dashboards. |
| D5 | **Observability: custom SQLite token store + Langfuse self-hosted** | Total control, per-token analysis, no mandatory cloud. |
| D6 | **Models: Ollama (HTTP) + Claude Max (CLI) + OpenCode (CLI)** | Claude Max has no API key — use the `claude` CLI. All wrapped as LangChain models. |
| D7 | **Streaming transport: SSE** for chat tokens | Simple, robust, one-way server→client; WS reserved for future bidi control. |
| D8 | **Idea generation is a first-class graph node** (`ideator`) | Core differentiator: novel, monetizable directions from papers + problem. |
| D9 | **Everything traced** — no model call bypasses the tracer | The "see everything" requirement is non-negotiable. |
| D10 | **Blindford exposure harness is built into observability** | Project owner is building Blindford (keep API keys off cloud via encryption). Aurora is the test rig: detect when/where a secret crosses a boundary, esp. to cloud models. |
| D11 | **Vault uses local Fernet key** (`data/vault.key`), secrets never leave process except for a genuine tool call | Mirrors Blindford's principle; lets us prove "raw key never sent to cloud LLM". |
| D12 | **Redact secrets before DB persistence** | Defense-in-depth; the harness itself must not store raw secrets. |
| D13 | **Claude CLI native streaming via stream-json** | Real per-token streaming + future cost capture from the `result` line. |
| D14 | **Exposure severity is a function of sink × location × managed** | A vaulted secret → cloud model = CRITICAL; expected tool use (token→GitHub) = INFO. |

## Available local Ollama models (detected)
- `llama3.2:3b`
- `phi3:latest`
- `kimi-k2.5:cloud`

## CLI tools detected on this machine
- `claude` (Claude Max) — `/opt/homebrew/bin/claude`
- `opencode` — `/opt/homebrew/bin/opencode`
- `ollama` — `/opt/homebrew/bin/ollama`
- `uv` — `/opt/homebrew/bin/uv`
