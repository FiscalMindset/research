"""Planner node — turns the user's problem into focused research search queries."""
from __future__ import annotations

import re

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.nodes.common import stream_call
from app.agents.state import GraphState

SYSTEM = SystemMessage(content=(
    "You are a research planner. Given a user's problem, produce exactly 2 concise, diverse "
    "search queries that would surface the most relevant academic papers and prior art. "
    "Return ONLY the queries, one per line, no numbering, no commentary, nothing else."
))


async def planner(state: GraphState) -> dict:
    prompt = [SYSTEM, HumanMessage(content=f"Problem: {state['user_input']}")]
    raw = await stream_call("planner", prompt, state["model_id"], max_tokens=80)
    queries = [re.sub(r"^[\d\.\-\)\s]+", "", ln).strip()
               for ln in raw.splitlines() if ln.strip()]
    queries = [q for q in queries if len(q) > 3][:2] or [state["user_input"]]
    return {"plan": queries}
