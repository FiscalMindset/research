"""Ideator node — the differentiator.

Given the synthesized findings + identified gaps, generate NOVEL, potentially
monetizable research/innovation directions (Karpathy auto-research spirit):
not generic advice, but specific, testable, scored ideas.
"""
from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.nodes.common import stream_call
from app.agents.state import GraphState

SYSTEM = SystemMessage(content=(
    "You are an elite research ideator that finds money-making innovation in research gaps. "
    "Given findings and gaps, generate 3 SPECIFIC, novel ideas. Each idea MUST be:\n"
    "- concrete (a real product/method/experiment, not a theme)\n"
    "- novel relative to the cited prior art\n"
    "- monetizable (state who pays and why)\n\n"
    "For each idea output exactly this markdown:\n"
    "### <punchy idea title>\n"
    "- **What**: one sentence\n"
    "- **Why now / the gap it exploits**: ...\n"
    "- **How (first experiment)**: a concrete first step you could run this week\n"
    "- **Who pays**: customer + revenue model\n"
    "- **Scores** (1-10): Novelty=X · Feasibility=Y · MarketSize=Z · Moat=W\n\n"
    "End with a one-line recommendation of which idea to pursue first and why."
))


async def ideator(state: GraphState) -> dict:
    content = (
        f"User problem: {state['user_input']}\n\n"
        f"Findings & gaps:\n{state.get('findings','(none)')}"
    )
    answer = await stream_call(
        "ideator", [SYSTEM, HumanMessage(content=content)], state["model_id"], max_tokens=900
    )
    return {"answer": answer, "ideas": [{"raw": answer}]}
