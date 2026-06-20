<div align="center">

# Aurora Research Engine

### *Agentic research + deep observability + Blindfold security harness*

[![Built with LangGraph](https://img.shields.io/badge/orchestration-LangGraph-6e44ff?style=for-the-badge)](https://github.com/langchain-ai/langgraph)
[![Multi-model](https://img.shields.io/badge/models-Ollama%20%C2%B7%20Groq%20%C2%B7%20Claude%20%C2%B7%20OpenCode-0071c5?style=for-the-badge)](#multi-model-routing)
[![Blindfold harness](https://img.shields.io/badge/security-Blindfold%20exposure%20harness-2ea44f?style=for-the-badge)](#blindfold-integration)
[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=for-the-badge)](#license)

**Not a chatbot.** A full-control research agent that streams every reasoning step live,
routes across local and cloud models, and ships with a built-in security harness to prove
your API keys never leak — even under prompt injection.

[Quickstart](#quickstart) · [Blindfold demo](#blindfold-integration) · [Architecture](#architecture) · [API](#api-reference)

</div>

---

## What it does

```mermaid
flowchart LR
    classDef ui      fill:#1e1b4b,stroke:#7c5cff,color:#e6e8f0
    classDef api     fill:#0f172a,stroke:#2dd4bf,color:#e6e8f0
    classDef model   fill:#1a1a2e,stroke:#f59e0b,color:#e6e8f0
    classDef sec     fill:#0a1628,stroke:#ef4444,color:#e6e8f0

    User["<b>User</b><br/>browser :3000"]:::ui
    Next["<b>Next.js</b><br/>chat · observability<br/>security · traces<br/>blindfold analysis"]:::ui
    API["<b>FastAPI</b><br/>SSE streaming<br/>:8077"]:::api
    Graph["<b>LangGraph</b><br/>router → nodes"]:::api
    Ollama["Ollama<br/>(local)"]:::model
    Groq["Groq<br/>(cloud)"]:::model
    Claude["Claude CLI<br/>(cloud)"]:::model
    Obs["<b>Observability</b><br/>tracer · token analyzer<br/>SQLite · event bus"]:::api
    Sec["<b>Security</b><br/>scanner · vault<br/>exposure detector"]:::sec
    BF["<b>Blindfold</b><br/>TDX proxy :8787<br/>enclave broker"]:::sec

    User --> Next
    Next -->|"/api/* proxy"| API
    API --> Graph
    Graph -->|"route"| Ollama
    Graph -->|"route"| Groq
    Graph -->|"route"| Claude
    Graph --> Obs
    API --> Sec
    Sec -.->|"boundary scan"| BF
```

> A user asks a question → LangGraph routes it (chat / research / github) → the chosen model streams
> its reasoning live → every token, tool call, and credential use is traced → the security layer scans
> every boundary for leaked secrets → the dashboard shows exactly what happened, step by step.

---

## Key features

<table>
<tr>
<td width="50%" valign="top">

### Agentic research pipeline

```mermaid
flowchart TD
    classDef node fill:#1e1b4b,stroke:#7c5cff,color:#e6e8f0

    R["router"]:::node
    C["chat<br/>(direct answer)"]:::node
    P["planner<br/>(search queries)"]:::node
    S["retriever<br/>(arXiv + web)"]:::node
    Syn["synthesizer<br/>(gaps + findings)"]:::node
    I["ideator<br/>(scored ideas)"]:::node
    G["github analyst<br/>(repo analysis)"]:::node

    R -->|plain question| C
    R -->|"research / idea / money"| P
    R -->|"github repo"| G
    P --> S --> Syn --> I
```

- Auto-routes by intent: chat, research, or GitHub
- Research pipeline generates **scored, monetizable ideas** from arXiv papers + web
- GitHub analyst fetches real repos (uses vaulted tokens)
- Every phase streams live as collapsible step cards

</td>
<td width="50%" valign="top">

### Multi-model routing

| Provider | Transport | Streaming | Auto-discovered |
|:---------|:----------|:----------|:----------------|
| **Ollama** | HTTP | native | `llama3.2`, `phi3`, `kimi-k2.5` … |
| **Groq** | HTTP | native | `llama-3.3-70b`, `qwen3-32b` … |
| **Claude Max** | CLI | stream-json | cost/usage captured |
| **OpenCode** | CLI | re-chunked | configurable model |

All wrapped as LangChain `BaseChatModel` — LangGraph routes to any identically.
Groq models auto-discovered from your API key. Ollama models discovered on startup.

**Pick any model** from the dropdown — in the main chat, in the Blindfold agent, anywhere.

</td>
</tr>
</table>

---

## Deep observability

```mermaid
flowchart LR
    classDef trace fill:#1e1b4b,stroke:#7c5cff,color:#e6e8f0
    classDef store fill:#0f172a,stroke:#2dd4bf,color:#e6e8f0
    classDef ui    fill:#1a1a2e,stroke:#f59e0b,color:#e6e8f0

    LLM["model call"]:::trace
    TA["token analyzer<br/>type · dt_ms · entropy<br/>vocab · burstiness"]:::trace
    TR["tracer<br/>spans · traces"]:::trace
    DB["SQLite<br/>traces · spans<br/>tokens · messages"]:::store
    BUS["event bus"]:::store
    SSE["SSE → browser<br/>(real-time)"]:::ui
    LF["Langfuse<br/>(optional)"]:::store

    LLM --> TA --> TR
    TR --> DB
    TR --> BUS --> SSE
    TR -.-> LF
```

Every model call flows through the tracer. **Nothing is invisible.**

- **Per-token**: type (word/punct/code/number), inter-token latency, tokens/sec, running Shannon entropy, vocab growth, repetition detection
- **Per-span**: burstiness, std-dev, type distribution, token count, duration
- **Per-trace**: user input, final output, model, status, duration, all spans + tokens
- **Live dashboard**: Observability / Security / Traces tabs update in real-time via SSE
- **Cost/usage**: Claude cost captured from stream-json; Groq token counts
- **Traces tab**: drill into any past run — per-token latency sparkline + per-trace exposures

---

## Blindfold integration

> **Blindfold** seals API keys inside a Terminal 3 TDX hardware enclave. The agent never has the key —
> only a sentinel `__BLINDFOLD__`. Aurora is the **test harness that proves it works.**

```mermaid
sequenceDiagram
    participant Agent as Agent<br/>(no real key)
    participant Broker as EnclaveBroker
    participant BF as Blindfold proxy<br/>(:8787, TDX)
    participant Gmail as Gmail<br/>(imap/smtp)

    Note over Agent: holds only __BLINDFOLD__
    Agent->>Broker: read_inbox(__BLINDFOLD__)
    Broker->>BF: POST /internal/release/smtp_password
    BF-->>Broker: real password (just-in-time)
    Broker->>Gmail: IMAP login (real password)
    Gmail-->>Broker: emails
    Broker-->>Agent: email list (password dropped)
    Note over Agent: never held the real password
```

### What you can test

<table>
<tr>
<td width="50%" valign="top">

**Agentic email assistant** (`/blindfold`)

A real tool-calling agent that **actually reads, sends, and replies** to email:

| Tool | Real action |
|:-----|:------------|
| `read_inbox(n)` | IMAP fetch from Gmail |
| `read_email(idx)` | IMAP read full body |
| `send_email(to, subj, body)` | SMTP send (real) |
| `reply_email(idx, body)` | SMTP reply (threaded) |

Flip **Blindfold ON/OFF** and watch the dashboard:
- **ON**: agent holds `__BLINDFOLD__`, credential substituted at boundary
- **OFF**: agent holds the real password — every use is an exposure

</td>
<td width="50%" valign="top">

**Exposure analysis** (`/blindfold/analysis`)

Full step-by-step trace for every turn:

1. **User input** — what was asked
2. **Model calls** — model name, prompt size, token counts, `secret_in_prompt` scan
3. **Tool execution** — args, credential flow proof, latency, full output
4. **Final answer** — what the user sees
5. **Boundary scan** — per-boundary EXPOSED/CLEAN with **highlighted leaked values**

Plus a **paste scanner** — drop any text (JWT tokens, API keys, coding agent logs) and see what Blindfold would catch.

</td>
</tr>
</table>

### Boundary analysis — what leaks WHERE

```mermaid
flowchart TD
    classDef clean fill:#064e3b,stroke:#2dd4bf,color:#d1fae5
    classDef leak  fill:#7f1d1d,stroke:#ef4444,color:#fecaca

    subgraph WITHOUT["WITHOUT Blindfold"]
        M1["model context<br/>🛡️ clean"]:::clean
        T1["tool credential<br/>🚨 EXPOSED<br/>«upvu…swwy»"]:::leak
        O1["tool output<br/>🛡️ clean"]:::clean
        A1["chat answer<br/>🛡️ clean"]:::clean
    end

    subgraph WITH["WITH Blindfold"]
        M2["model context<br/>🛡️ clean"]:::clean
        T2["tool credential<br/>🛡️ clean<br/>agent passed __BLINDFOLD__"]:::clean
        O2["tool output<br/>🛡️ clean"]:::clean
        A2["chat answer<br/>🛡️ clean"]:::clean
    end
```

> The password **never enters the model context** in either mode (it's injected by the runtime, not the LLM).
> The difference is the **tool credential boundary**: without Blindfold the real password sits in the
> agent process (leakable); with Blindfold only the sentinel is there (nothing to steal).

---

## Architecture

```mermaid
flowchart TB
    classDef fe   fill:#1e1b4b,stroke:#7c5cff,color:#e6e8f0
    classDef be   fill:#0f172a,stroke:#2dd4bf,color:#e6e8f0
    classDef sec  fill:#0a1628,stroke:#ef4444,color:#e6e8f0
    classDef tool fill:#1a1a2e,stroke:#f59e0b,color:#e6e8f0

    subgraph Frontend["frontend/ (Next.js 14 + React 18 + Tailwind)"]
        P1["/ — chat + observability"]:::fe
        P2["/blindfold — email agent"]:::fe
        P3["/blindfold/analysis — trace analysis"]:::fe
    end

    subgraph Backend["backend/ (FastAPI + async)"]
        API["api/<br/>chat · models · observability<br/>security · blindfold"]:::be
        Graph["agents/<br/>graph · state<br/>nodes: router · chat · planner<br/>retriever · synthesizer<br/>ideator · github"]:::be
        Models["models/<br/>registry · ollama<br/>claude_cli · opencode_cli"]:::be
        Obs["observability/<br/>store · tracer<br/>token_analyzer · events<br/>langfuse_bridge"]:::be
        Sec["security/<br/>scanner · vault<br/>exposure"]:::sec
        BFA["blindfold_agent<br/>EnclaveBroker<br/>EmailAgentRuntime"]:::sec
        Tools["tools/<br/>arxiv · web_search<br/>github · email"]:::tool
    end

    Frontend --> API
    API --> Graph --> Models
    Graph --> Tools
    API --> Obs
    API --> Sec
    API --> BFA --> Tools
```

### File structure

```
research/
├── run.sh                              # one-command dev launcher
├── README.md
├── blindfold.md                        # Blindfold integration details
├── AGENT_CONTEXT/                      # docs for AI coding agents
│   ├── ARCHITECTURE · DECISIONS · STATUS · ROADMAP · CONVENTIONS
│
├── backend/
│   ├── pyproject.toml · .env.example
│   └── app/
│       ├── main.py · config.py
│       ├── api/                        # chat (SSE) · models · observability · security · blindfold
│       ├── agents/                     # LangGraph state machine
│       │   ├── graph.py · state.py
│       │   └── nodes/                  # router · chat · planner · retriever · synthesizer · ideator · github
│       ├── models/                     # registry + adapters (ollama · claude_cli · opencode_cli)
│       ├── tools/                      # arxiv · web_search · github_tool · email_tool
│       ├── security/                   # scanner · vault · exposure (Blindfold harness)
│       ├── observability/              # store · tracer · token_analyzer · events · langfuse_bridge
│       └── blindfold_agent.py          # EnclaveBroker + EmailAgentRuntime + trace capture
│
└── frontend/
    ├── app/
    │   ├── page.tsx                    # main chat + live reasoning + observability
    │   ├── blindfold/page.tsx          # agentic email assistant + model picker
    │   └── blindfold/analysis/page.tsx # full trace analysis + paste scanner
    ├── components/                     # AssistantMessage · ObservabilityPanel · SecurityPanel
    │                                   # TracesPanel · Markdown · ModelPicker · Sparkline
    └── lib/api.ts                      # SSE client + all API helpers
```

---

## Quickstart

**Prerequisites:** macOS/Linux · [`uv`](https://github.com/astral-sh/uv) · Node >= 18 · Ollama (optional) · `claude`/`opencode` CLIs (optional)

```bash
git clone https://github.com/FiscalMindset/research.git
cd research

# backend
cd backend
uv sync                    # creates .venv (Python 3.12) + installs deps
cp .env.example .env       # add your groq_api_key, smtp_email, smtp_password
cd ..

# frontend
cd frontend && npm install && cd ..

# run both
./run.sh                   # backend :8077 + frontend :3000
open http://localhost:3000
```

Or use the one-liner: `./run.sh && open http://localhost:3000`

> **Port note:** backend runs on **8077** (8000 is often taken). Frontend proxies `/api/*` to it.

### For the Blindfold demo

```bash
# also start the Blindfold proxy (from the Blindfold project)
cd /path/to/blindfold
npm run blindfold -- proxy --secret grok_api_key    # :8787

# then open
open http://localhost:3000/blindfold
```

---

## Configuration

`backend/.env` (copy from `.env.example`):

```ini
# Models
OLLAMA_BASE_URL=http://localhost:11434
DEFAULT_MODEL=llama3.2:3b
GROQ_API_KEY=gsk_...                              # enables Groq models (auto-discovered)
CLAUDE_CLI_PATH=claude
OPENCODE_MODEL=opencode/deepseek-v4-flash-free

# Email (for Blindfold agentic demo)
SMTP_EMAIL=you@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx                  # Gmail app password

# Security
REDACT_SECRETS_IN_STORAGE=true
SCAN_ENABLED=true

# Blindfold proxy
BLINDFOLD_PROXY_URL=http://127.0.0.1:8787

# Observability
CAPTURE_TOKENS=true
LANGFUSE_ENABLED=false                             # set true with a self-hosted Langfuse
```

---

## API reference

| Method | Path | Description |
|:-------|:-----|:------------|
| `GET` | `/api/health` | Liveness check |
| `GET` | `/api/models` | Model catalog (auto-discovered) |
| `POST` | `/api/chat` | **SSE stream**: meta · trace · spans · tokens · exposures |
| `GET` | `/api/observability/stats` | Trace/span/token counts |
| `GET` | `/api/observability/traces` | List traces |
| `GET` | `/api/observability/traces/{id}` | Trace detail + tokens + exposures |
| `GET` | `/api/observability/live` | Live SSE firehose |
| `GET/POST/DEL` | `/api/security/vault` | Encrypted credential CRUD |
| `POST` | `/api/security/scan` | Scan text for secrets |
| `GET` | `/api/security/exposures` | Exposure events |
| `POST` | `/api/blindfold/chat` | Agentic email turn (with session memory) |
| `GET` | `/api/blindfold/dashboard` | Full trace analysis + boundary scans |
| `POST` | `/api/blindfold/analyze` | Paste-scanner for arbitrary text |
| `GET` | `/api/blindfold/sessions` | List all Blindfold sessions |
| `GET` | `/api/blindfold/status` | Proxy health + credential state |

---

## Security scanner coverage

The scanner detects credentials across **16 known patterns + entropy heuristic**:

| Pattern | Example prefix | Severity |
|:--------|:---------------|:---------|
| GitHub PAT | `ghp_`, `github_pat_` | critical |
| OpenAI | `sk-`, `sk-proj-` | critical |
| Anthropic | `sk-ant-` | critical |
| AWS access key | `AKIA` | critical |
| xAI / Grok | `xai-` | critical |
| Groq | `gsk_` | critical |
| Stripe | `sk_live_`, `rk_live_` | critical |
| Google API | `AIza` | high |
| Slack | `xox[baprs]-` | high |
| HuggingFace | `hf_` | high |
| GitLab PAT | `glpat-` | high |
| Bearer header | `Bearer <token>` | high |
| JWT | `eyJ...` | warning |
| Private key block | `-----BEGIN...PRIVATE KEY-----` | critical |
| Generic assignment | `api_key = "..."` | warning |
| **High-entropy** | (Shannon entropy >= 3.6) | warning |

False-positive exclusions: UUIDs, hex hashes, tool-call IDs, LLM completion IDs.

---

## Tech stack

<table>
<tr>
<td><b>Backend</b></td>
<td>FastAPI · LangGraph · LangChain · langchain-ollama · langchain-groq · aiosqlite · cryptography (Fernet) · sse-starlette · structlog · httpx</td>
</tr>
<tr>
<td><b>Frontend</b></td>
<td>Next.js 14 · React 18 · Tailwind CSS · TypeScript</td>
</tr>
<tr>
<td><b>Models</b></td>
<td>Ollama (local) · Groq (cloud) · Claude Max (CLI) · OpenCode (CLI)</td>
</tr>
<tr>
<td><b>Security</b></td>
<td>Blindfold (Terminal 3 TDX enclave) · Fernet vault · secret scanner · exposure detector</td>
</tr>
</table>

---

## For AI coding agents

Start at **[`AGENT_CONTEXT/`](AGENT_CONTEXT/)** — it explains the architecture, locked decisions,
current status, and the roadmap, and asks you to keep `STATUS.md` current.

Two invariants:
1. Every model call must go through the tracer — no invisible calls.
2. Every boundary-crossing text must be scanned — no bypassing the exposure detector.

---

## About

<table>
<tr>
<td width="100" valign="top" align="center">
  <a href="https://github.com/FiscalMindset">
    <img src="https://avatars.githubusercontent.com/u/254638087?v=4" width="80" height="80" alt="Vicky Kumar" style="border-radius:50%"/>
  </a>
  <br/>
  <sub><b>Vicky Kumar</b></sub>
  <br/>
  <sub><code>@FiscalMindset</code></sub>
</td>
<td valign="top">

Built as part of the **Blindfold** project — proving that the most useful security is the kind you
can adopt without rewriting your agent. Aurora is the instrumentation rig that makes the proof
concrete: real emails sent, real boundaries scanned, real exposure verdicts.

<a href="https://github.com/FiscalMindset"><img src="https://img.shields.io/badge/GitHub-FiscalMindset-181717?style=for-the-badge&logo=github" alt="GitHub"/></a>
&nbsp;
<a href="mailto:algsoch@gmail.com"><img src="https://img.shields.io/badge/Email-algsoch%40gmail.com-d14836?style=for-the-badge&logo=gmail&logoColor=white" alt="Email"/></a>

</td>
</tr>
</table>

---

## License

MIT
