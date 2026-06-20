# Aurora Research Engine — Backend

FastAPI + LangGraph agentic research backend with multi-model routing and deep token observability.

See `../AGENT_CONTEXT/` for full architecture and status.

## Setup
```bash
uv sync                 # creates .venv (Python 3.12) and installs deps
cp .env.example .env    # configure
uv run uvicorn app.main:app --reload --port 8000
```
