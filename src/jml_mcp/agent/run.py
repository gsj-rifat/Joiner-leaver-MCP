# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""One run for one ticket: go on where the last one stopped, until it is done or has to wait."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from langgraph.types import Command
from langsmith import tracing_context

from jml_mcp.agent.graph import Graph
from jml_mcp.agent.state import AgentState, WaitFor
from jml_mcp.core.entities.base import FrozenModel
from jml_mcp.core.logic.issue_key import is_valid_issue_key

# Far above what the longest plan needs, so only a loop that never ends can reach it.
_MAX_NODES = 500


class Outcome(StrEnum):
    FINISHED = "finished"
    ASKED = "asked"  # the requester has to answer on the ticket
    OTHER_TOPIC = "other_topic"
    WAITING = "waiting"


class RunReport(FrozenModel):
    """Where a ticket stands after a run. `until` is set only when it waits for a time."""

    issue_key: str
    outcome: Outcome
    plan_id: str | None = None
    waiting_for: WaitFor | None = None
    until: datetime | None = None


class TicketAgent:
    def __init__(self, graph: Graph) -> None:
        self._graph = graph

    async def run(self, issue_key: str) -> RunReport:
        """Raises `AgentStop`. Calling it again is always safe, also after a crash."""
        if not is_valid_issue_key(issue_key):
            raise ValueError("not a valid issue key, expected something like HR-142")
        config: Any = {"configurable": {"thread_id": issue_key}, "recursion_limit": _MAX_NODES}
        # Tracing would send ticket text to another company, whatever the environment says.
        with tracing_context(enabled=False):
            saved = await self._graph.aget_state(config)
            if not saved.next and saved.values.get("outcome") == Outcome.FINISHED:
                return self._report(issue_key, saved.values)
            # `sync`: a node starts only after the one before it is saved.
            await self._graph.ainvoke(self._start(issue_key, saved), config, durability="sync")
            return self._report(issue_key, (await self._graph.aget_state(config)).values)

    def _start(self, issue_key: str, saved: Any) -> Any:
        if saved.interrupts:
            return Command(resume=True)
        if saved.next:
            return None  # it crashed or stopped here, so this node starts over
        return AgentState(issue_key=issue_key, replans=0)

    def _report(self, issue_key: str, state: Any) -> RunReport:
        waiting = state.get("waiting")
        return RunReport(
            issue_key=issue_key,
            outcome=Outcome.WAITING if waiting else Outcome(state["outcome"]),
            plan_id=state["plan_id"],
            waiting_for=waiting["reason"] if waiting else None,
            until=waiting["until"] if waiting else None,  # ISO text, parsed by the model
        )
