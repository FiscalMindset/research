# AGENT_CONTEXT — Start Here

> This folder is the shared brain for **any AI coding agent** working on this project.
> Read these files **before** writing code. Update `STATUS.md` after every meaningful change.

## What is this project?

**Aurora Research Engine** — a full-control, fully-observable **agentic research system**.

It is NOT a simple chatbot. Goals:

1. **Agentic research** orchestrated with **LangGraph** (multi-node graph, not a single prompt).
2. **Multi-model routing** across local **Ollama** models, **Claude Max (via CLI)**, and
   **OpenCode (via CLI)** — all wrapped as LangChain chat models.
3. **Deep observability** — capture *everything*: every user input, every output, every token,
   timing, cost, and semantic analysis (basic → advanced) per request.
4. **Idea generation** — given research papers + a user's problem, generate *novel, potentially
   monetizable* research/innovation directions (Karpathy auto-research style), not generic answers.
5. **Beautiful, controllable frontend** (Next.js) with live streaming + observability dashboards.

## Read order for a new agent

1. `ARCHITECTURE.md` — system design, folder map, data flow.
2. `DECISIONS.md` — locked technical choices and *why* (don't re-litigate these).
3. `STATUS.md` — what's done, in progress, and what to do next. **Always current.**
4. `ROADMAP.md` — phased plan toward the full vision.
5. `CONVENTIONS.md` — coding standards so all agents stay consistent.

## Golden rules for agents

- **Update `STATUS.md`** whenever you finish a unit of work. Keep "Next steps" accurate.
- **Never break the observability contract**: every model call must go through the tracer.
- **Keep model adapters uniform** — anything callable must look like a LangChain `BaseChatModel`.
- **No secrets in code.** Use `backend/.env` (see `.env.example`).
- **Small, testable commits.** Verify the chat loop still streams before moving on.
