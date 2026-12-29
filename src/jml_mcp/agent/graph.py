# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The fixed flow. The model is one node in it and chooses no edge but "ask" instead of "show"."""

from typing import Any, Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from jml_mcp.agent.errors import codes_only
from jml_mcp.agent.nodes import Nodes, pause
from jml_mcp.agent.state import AgentState

type Graph = CompiledStateGraph[AgentState, Any, AgentState, AgentState]


def _after_opening(state: AgentState) -> Literal["make_plan", "read_text"]:
    """Without a type no planner is guessed. The model only tells whether it is a request at all."""
    return "make_plan" if state["request_type"] else "read_text"


def _after_planning(state: AgentState) -> Literal["read_text", "ask"]:
    return "read_text" if state["plan_id"] else "ask"


def _after_reading(state: AgentState) -> Literal["show_plan", "ask"]:
    fits = state["plan_id"] and not state["contradicts"] and not state["other_topic"]
    return "show_plan" if fits else "ask"


def _after_asking(state: AgentState) -> str:
    return "open_ticket" if state["move"] == "replan" else END


def _after_looking(state: AgentState) -> str:
    if state["move"] == "replan":
        return "open_ticket"
    if state["move"] == "run":
        return "run_step"
    return "tell" if state["report"] else _after_telling(state)


def _after_telling(state: AgentState) -> str:
    return END if state["move"] == "finish" else "pause"


def build_graph(nodes: Nodes, checkpointer: BaseCheckpointSaver[Any]) -> Graph:
    graph: StateGraph[AgentState, Any, AgentState, AgentState] = StateGraph(AgentState)
    for name in (
        "open_ticket",
        "make_plan",
        "read_text",
        "ask",
        "show_plan",
        "look",
        "run_step",
        "tell",
    ):
        action: Any = codes_only(getattr(nodes, name))
        graph.add_node(name, action)
    graph.add_node("pause", pause)
    graph.add_edge(START, "open_ticket")
    graph.add_conditional_edges("open_ticket", _after_opening)
    graph.add_conditional_edges("make_plan", _after_planning)
    graph.add_conditional_edges("read_text", _after_reading)
    graph.add_conditional_edges("ask", _after_asking, ["open_ticket", END])
    graph.add_edge("show_plan", "look")
    graph.add_conditional_edges(
        "look", _after_looking, ["open_ticket", "run_step", "tell", "pause", END]
    )
    graph.add_edge("run_step", "look")
    graph.add_conditional_edges("tell", _after_telling, ["pause", END])
    graph.add_edge("pause", "show_plan")
    return graph.compile(checkpointer=checkpointer)
