"""Chat node — straightforward conversational answer with full streaming."""
from __future__ import annotations

from langchain_core.messages import SystemMessage

from app.agents.nodes.common import stream_call
from app.agents.state import GraphState

SYSTEM = SystemMessage(content=(
    "You are Aurora, a sharp, candid research assistant. Be precise and useful. "
    "Prefer concrete specifics over generic advice."
))


async def chat(state: GraphState) -> dict:
    messages = [SYSTEM, *state["messages"]]
    answer = await stream_call("chat", messages, state["model_id"])
    return {"answer": answer}
