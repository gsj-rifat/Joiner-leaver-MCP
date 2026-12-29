# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The steps of the agent. Each has at most one effect outside, so each can be repeated alone."""

from dataclasses import dataclass
from typing import Any

from langgraph.types import interrupt

from jml_mcp.agent.decision import decide
from jml_mcp.agent.errors import AgentStop, StopCode
from jml_mcp.agent.reader import TicketReader
from jml_mcp.agent.state import AgentState
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.request_server import RefusalCode, RequestServer, ServerRefusal

MAX_REPLANS = 3
_ASK_AGAIN = {RefusalCode.NOTHING_TO_ASK, RefusalCode.FIELD_BLANK}
_SHOW_AGAIN = {RefusalCode.FORM_CHANGED, RefusalCode.PLAN_SUPERSEDED, RefusalCode.TICKET_APPROVED}


def _replan(state: AgentState) -> dict[str, Any]:
    """Start over with the ticket as it is now, but not for ever."""
    if state["replans"] >= MAX_REPLANS:
        raise AgentStop(StopCode.TICKET_KEEPS_CHANGING)
    return {"move": "replan", "replans": state["replans"] + 1}


@dataclass(frozen=True)
class Nodes:
    server: RequestServer
    reader: TicketReader

    async def open_ticket(self, state: AgentState) -> dict[str, Any]:
        """Learn the request type, and forget everything an earlier pass decided."""
        kind = (await self.server.get_request(state["issue_key"])).fields.request_type
        return {
            "request_type": kind.value if kind else None,
            "plan_id": None,
            "contradicts": [],
            "other_topic": False,
            "refused": None,
            "tried": [],
            "waiting": None,
            "outcome": None,
        }

    async def make_plan(self, state: AgentState) -> dict[str, Any]:
        kind = RequestType(state["request_type"] or "")
        answer = await self.server.plan(kind, state["issue_key"])
        return {"plan_id": answer.plan.plan_id if answer.plan else None}

    async def read_text(self, state: AgentState) -> dict[str, Any]:
        """The only model call. The ticket is fetched again, so its text is never in the state."""
        reading = await self.reader.read(await self.server.get_request(state["issue_key"]))
        return {
            "other_topic": reading.other_topic,
            "contradicts": [field.value for field in reading.contradicts],
        }

    async def ask(self, state: AgentState) -> dict[str, Any]:
        other = state["other_topic"]
        said = TicketReading.model_validate(
            {"other_topic": other, "contradicts": [] if other else state["contradicts"]}
        )
        try:
            await self.server.post_questions(state["issue_key"], said)
        except ServerRefusal as refusal:
            if refusal.code not in _ASK_AGAIN:
                raise
            return _replan(state)  # the form was completed in the meantime
        return {"move": "finish", "outcome": "other_topic" if other else "asked"}

    async def show_plan(self, state: AgentState) -> dict[str, Any]:
        """Also the first thing after a pause: a repeat posts nothing, a changed form is refused."""
        try:
            await self.server.post_plan(state["plan_id"] or "")
        except ServerRefusal as refusal:
            if refusal.code not in _SHOW_AGAIN:
                raise
            return {"refused": refusal.code.value, "tried": []}
        return {"refused": None, "tried": []}

    async def look(self, state: AgentState) -> dict[str, Any]:
        """Read approval and progress from the server and decide. Nothing remembered counts."""
        plan_id = state["plan_id"] or ""
        refused = RefusalCode(state["refused"]) if state["refused"] else None
        check = await self.server.check_approval(plan_id)
        history = await self.server.get_audit(plan_id)
        found = decide(check, history, refused, state["tried"])
        if found.move == "replan":
            return _replan(state)
        until = found.until.isoformat() if found.until else None
        return {
            "move": found.move,
            "step_id": found.step_id,
            "report": found.report,
            "waiting": {"reason": found.wait_for, "until": until} if found.move == "wait" else None,
            "outcome": "finished" if found.move == "finish" else None,
        }

    async def run_step(self, state: AgentState) -> dict[str, Any]:
        """One step. If the server refuses it, `look` finds out from the record what that means."""
        step_id = state["step_id"] or ""
        try:
            await self.server.execute_step(state["plan_id"] or "", step_id)
        except ServerRefusal:
            pass
        return {"tried": [*state["tried"], step_id]}

    async def tell(self, state: AgentState) -> dict[str, Any]:
        try:
            await self.server.post_result(state["plan_id"] or "")
        except ServerRefusal as refusal:
            if refusal.code is not RefusalCode.NOT_POSTED:
                raise
        return {"report": False}


async def pause(state: AgentState) -> dict[str, Any]:
    """Waiting has a node of its own without any effect, because a resumed node starts over."""
    interrupt(state["waiting"])
    return {"waiting": None, "replans": 0}
