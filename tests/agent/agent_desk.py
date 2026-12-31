# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The agent at work: the real server and its tools, a real checkpoint file, and a fake model."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastmcp import Client
from pydantic import BaseModel

from jml_mcp.adapters.server.mcp_client import McpRequestServer
from jml_mcp.agent.run import RunReport
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.infrastructure.agent_container import open_agent
from jml_mcp.server import build_server

from ..execution_desk import BOSS, JOINER, LEAVER, ExecutionDesk
from ..fakes import FakeLLMClient
from ..planning import MATRIX, make_approvals

FITS = TicketReading(other_topic=False, contradicts=())
OTHER_TOPIC = TicketReading(other_topic=True, contradicts=())


class NoRunbooks:
    """The agent has no use for the search, so a call fails the test."""


class AgentDesk(ExecutionDesk):
    """`answer` is what the fake model says. The server and its clock are those of the desk."""

    def __init__(
        self, folder: Path, fields: dict[str, str] = JOINER, *, dry_run: bool = False
    ) -> None:
        super().__init__(fields, dry_run=dry_run)
        self.file = folder / "agent.db"
        self.answer: BaseModel | Exception = FITS
        self.llm = FakeLLMClient(lambda _system, _user: self.answer)
        self.called: list[str] = []  # every tool call that reached the server, in order
        self.on_call: Callable[[str], None] = lambda _name: None

    def app(self) -> Any:
        approvals = make_approvals(self.planning, self.tickets)
        runbooks: Any = NoRunbooks()
        return build_server(
            self.tickets, self.directory, self.planning, approvals, runbooks, self.execution
        )

    async def agent_run(self) -> RunReport:
        """One run as a new process would do it: nothing is kept but the file."""
        async with (
            Client(self.app()) as client,
            open_agent(self._watched(client), self.llm, self.file, MATRIX) as agent,
        ):
            return await agent.run("HR-1")

    def _watched(self, client: Any) -> McpRequestServer:
        desk = self

        class Watched(McpRequestServer):
            async def _call(self, name: str, **arguments: Any) -> dict[str, Any]:
                desk.called.append(name)
                desk.on_call(name)
                return await super()._call(name, **arguments)

        return Watched(client)

    def set_form(self, **changes: Any) -> None:
        fields = (JOINER if self.joiner else LEAVER) | changes
        self.tickets.set_fields("HR-1", TicketFields.model_validate(fields))

    def approve(self, by: str = BOSS) -> None:
        self.tickets.set_status("HR-1", "Approved", by)

    @property
    def comments(self) -> tuple[str, ...]:
        return self.tickets.comments("HR-1")

    async def done_steps(self) -> list[str]:
        """Every change the server recorded, so a step that ran twice is in it twice."""
        trail = await self.tickets.get_trail("HR-1")
        ids = dict.fromkeys(post.plan_id for post in trail.plan_posts)
        events = [event for plan_id in ids for event in await self.audit.events(plan_id)]
        return [str(event.step_id) for event in events if event.outcome == "done"]


def berlin_evening(month: int, day: int) -> datetime:
    """Half past six in Berlin in winter, half an hour after the cutoff."""
    return datetime(2027, month, day, 17, 30, tzinfo=UTC)
