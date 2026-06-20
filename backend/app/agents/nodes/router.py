"""Router node — decides whether a turn is plain chat, deep research, or repo analysis."""
from __future__ import annotations

import re

from app.agents.state import GraphState
from app.tools.github_tool import parse_repo

_RESEARCH_TRIGGERS = re.compile(
    r"\b(idea|ideas|research|paper|papers|innovat|novel|breakthrough|"
    r"monet|money|startup|invent|hypothes|state[- ]of[- ]the[- ]art|sota|"
    r"literature|survey|gap|opportunit)\w*",
    re.IGNORECASE,
)
# explicit intent to inspect a repository
_GITHUB_INTENT = re.compile(
    r"\b(github|repo|repository|pull request|codebase)\b|github\.com[/:][\w.-]+/[\w.-]+",
    re.IGNORECASE,
)


async def router(state: GraphState) -> dict:
    text = state.get("user_input", "")
    # GitHub path only when there's an actual owner/repo AND a repo-inspection intent
    if parse_repo(text) and _GITHUB_INTENT.search(text):
        route = "github"
    elif _RESEARCH_TRIGGERS.search(text):
        route = "research"
    else:
        route = "chat"
    return {"route": route}


def route_selector(state: GraphState) -> str:
    return state.get("route", "chat")
