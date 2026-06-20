"""Builds and compiles the Aurora research graph.

    START → router ─┬─(chat)─────────────────────────────────────────► chat ──► END
                    └─(research)─► planner ► retriever ► synthesizer ► ideator ► END
"""
from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from app.agents.nodes.chat import chat
from app.agents.nodes.github_node import github_analyst
from app.agents.nodes.ideator import ideator
from app.agents.nodes.planner import planner
from app.agents.nodes.retriever import retriever
from app.agents.nodes.router import route_selector, router
from app.agents.nodes.synthesizer import synthesizer
from app.agents.state import GraphState


def build_graph():
    g = StateGraph(GraphState)

    g.add_node("router", router)
    g.add_node("chat", chat)
    g.add_node("github_analyst", github_analyst)
    g.add_node("planner", planner)
    g.add_node("retriever", retriever)
    g.add_node("synthesizer", synthesizer)
    g.add_node("ideator", ideator)

    g.add_edge(START, "router")
    g.add_conditional_edges(
        "router", route_selector,
        {"chat": "chat", "research": "planner", "github": "github_analyst"},
    )
    g.add_edge("chat", END)
    g.add_edge("github_analyst", END)
    g.add_edge("planner", "retriever")
    g.add_edge("retriever", "synthesizer")
    g.add_edge("synthesizer", "ideator")
    g.add_edge("ideator", END)

    return g.compile()


@lru_cache
def get_graph():
    return build_graph()
