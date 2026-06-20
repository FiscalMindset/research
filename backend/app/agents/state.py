"""LangGraph state schema for the research engine."""
from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class GraphState(TypedDict, total=False):
    # conversation
    messages: Annotated[list[BaseMessage], add_messages]
    user_input: str
    session_id: str

    # routing
    route: str  # "chat" | "research"

    # research pipeline artifacts
    plan: list[str]
    retrieved: list[dict[str, Any]]
    findings: str
    ideas: list[dict[str, Any]]

    # output
    answer: str

    # observability context (passed through, not persisted as graph state)
    trace_id: str
    model_id: str
