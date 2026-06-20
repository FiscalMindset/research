"""Synthesizer node — condenses retrieved sources into findings + identifies gaps."""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.nodes.common import stream_call
from app.agents.state import GraphState

SYSTEM = SystemMessage(content=(
    "You are a research synthesizer. Read the provided sources and the user's problem. "
    "Produce a tight synthesis: (1) what is already known / state of the art, "
    "(2) the concrete GAPS and unsolved problems, (3) what nobody seems to be doing yet. "
    "Be specific and cite source titles inline. Keep it under 300 words."
))


def _format_sources(sources: list[dict]) -> str:
    lines = []
    for i, s in enumerate(sources[:6], 1):
        lines.append(f"[{i}] ({s.get('source')}) {s.get('title')}\n    {s.get('summary','')[:200]}")
    return "\n".join(lines) or "(no sources retrieved)"


async def synthesizer(state: GraphState) -> dict:
    sources = state.get("retrieved", [])
    content = (
        f"User problem: {state['user_input']}\n\n"
        f"Sources:\n{_format_sources(sources)}"
    )
    findings = await stream_call(
        "synthesizer", [SYSTEM, HumanMessage(content=content)], state["model_id"], max_tokens=300
    )
    return {"findings": findings}
