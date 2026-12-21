# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""One approved plan and everything around it, for tests of the tools that execute."""

import asyncio
from collections.abc import Coroutine
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from jml_mcp.adapters.graph.dry_run import DryRunDirectory
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import DryRunSubtasks, InMemorySubtasks
from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.core.entities.directory import ChangeResult, DirectoryAccount
from jml_mcp.core.entities.execution import StepRun
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.entities.ticket import Ticket, TicketFields
from jml_mcp.core.interfaces.directory import DirectoryError
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.tools.approval import post_plan
from jml_mcp.tools.execute import execute_step
from jml_mcp.tools.plan import plan_joiner, plan_leaver
from jml_mcp.tools.step_call import Execution

from .factories import DOMAIN, USER
from .planning import NOW, SETTINGS, make_approvals, make_planning

BOSS = "acc-boss"
NEW_USER = f"lena.neu@{DOMAIN}"
TICKET_TEXT = "secret ticket text"
ACCOUNT = DirectoryAccount(
    upn=USER,
    display_name="Max Muster",
    usage_location="DE",
    groups=frozenset({"GRP-Staff", "GRP-Sales"}),
    licenses=frozenset({"SKU-A"}),
)
JOINER = {
    "request_type": "joiner",
    "person_name": "Lena Neu",
    "role": "sales",
    "start_date": "2027-02-01",
}
LEAVER = {"request_type": "leaver", "person_name": "Max Muster", "end_date": "2027-01-31"}


class FlakyDirectory(InMemoryDirectory):
    """Counts what reaches it. It can hold a write back, or make it and lose the answer."""

    def __init__(self) -> None:
        groups = {"GRP-Staff", "GRP-Sales"}
        super().__init__([ACCOUNT], DOMAIN, groups=groups, licenses={"SKU-A"})
        self.writes = 0
        self.arrived = asyncio.Event()
        self.hold: asyncio.Event | None = None
        self.lose_next_answer = False

    async def _around(self, call: Coroutine[Any, Any, ChangeResult]) -> ChangeResult:
        self.writes += 1
        self.arrived.set()
        if self.hold is not None:
            await self.hold.wait()
        result = await call
        if self.lose_next_answer:
            self.lose_next_answer = False
            raise DirectoryError("timeout for lena.neu")
        return result

    async def _create_user(self, upn: str, display_name: str) -> ChangeResult:
        return await self._around(super()._create_user(upn, display_name))

    async def _add_group(self, upn: str, group: str) -> ChangeResult:
        return await self._around(super()._add_group(upn, group))

    async def _remove_group(self, upn: str, group: str) -> ChangeResult:
        return await self._around(super()._remove_group(upn, group))


class ExecutionDesk:
    """`now` is the server's clock. It starts late enough for every step."""

    def __init__(self, fields: dict[str, str] = JOINER, *, dry_run: bool = False) -> None:
        ticket = Ticket(
            issue_key="HR-1",
            summary="s",
            description=TICKET_TEXT,
            status="Open",
            reporter_id="acc-keller",
            created=NOW,
            fields=TicketFields.model_validate(fields),
        )
        self.now = datetime(2027, 6, 1, 12, 0, tzinfo=UTC)
        self.plan_id = ""
        self.joiner = fields["request_type"] == "joiner"
        self.directory = FlakyDirectory()
        self.tickets = InMemoryTicketProvider([ticket])
        self.subtasks = InMemorySubtasks(self.tickets)
        self.audit = InMemoryAuditStore()
        self.planning = make_planning(self.tickets, self.directory)
        self.execution = self._execution(dry_run)

    def _execution(self, dry_run: bool) -> Execution:
        settings = SETTINGS.model_copy(update={"dry_run": dry_run})
        preview = DryRunDirectory(self.directory, DOMAIN)
        return Execution(
            tickets=self.tickets,
            plans=self.planning.plans,
            engine=PythonPolicyEngine(settings),
            settings=settings,
            audit=self.audit,
            writer_for_plan=(lambda: preview) if dry_run else (lambda: self.directory),
            subtasks=DryRunSubtasks(self.subtasks) if dry_run else self.subtasks,
            now=lambda: self.now,
        )

    def go_live(self) -> None:
        self.execution = self._execution(dry_run=False)

    def break_part(self, **parts: object) -> None:
        self.execution = replace(self.execution, **parts)  # type: ignore[arg-type]

    async def plan(self) -> None:
        """Plan the ticket as it is now. The steps that run from here on are of this plan."""
        draft = await (plan_joiner if self.joiner else plan_leaver)(self.planning, "HR-1")
        assert draft.plan is not None
        self.plan_id = draft.plan.plan_id

    async def post(self) -> "ExecutionDesk":
        """Plan the ticket and show the plan on it, without an approval."""
        await self.plan()
        await post_plan(make_approvals(self.planning, self.tickets), self.plan_id)
        return self

    async def approved(self) -> "ExecutionDesk":
        await self.post()
        self.tickets.set_status("HR-1", "Approved", BOSS)
        return self

    async def run(self, *step_ids: str) -> list[StepRun]:
        return [await execute_step(self.execution, self.plan_id, step_id) for step_id in step_ids]

    async def statuses(self) -> dict[str, StepStatus]:
        plan = (await self.planning.plans.get(self.plan_id)).plan
        return {step.id: step.status for step in plan.steps}

    async def outcomes(self) -> list[str]:
        return [event.outcome.value for event in await self.audit.events(self.plan_id)]
