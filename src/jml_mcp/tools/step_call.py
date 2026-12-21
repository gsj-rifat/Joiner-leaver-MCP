# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What the executing tools work with, and how one call of a step is recorded."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.core.entities.execution import StepRun
from jml_mcp.core.entities.plan import Step, StepStatus, StoredPlan
from jml_mcp.core.entities.policy import PolicyMode, PolicySettings
from jml_mcp.core.interfaces.audit import AuditStore
from jml_mcp.core.interfaces.directory import DirectoryWriter
from jml_mcp.core.interfaces.plans import PlanStore
from jml_mcp.core.interfaces.policy import PolicyEngine
from jml_mcp.core.interfaces.subtasks import SubtaskWriter
from jml_mcp.core.interfaces.tickets import TicketSystem
from jml_mcp.core.logic.idempotency import idempotency_key


@dataclass(frozen=True)
class Execution:
    """Everything the executing tools work with. `infrastructure/container.py` wires it."""

    tickets: TicketSystem
    plans: PlanStore
    engine: PolicyEngine
    settings: PolicySettings
    audit: AuditStore
    writer_for_plan: Callable[[], DirectoryWriter]
    subtasks: SubtaskWriter
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    # Keeps a change alive whose caller went away, so that its result is still recorded.
    running: set[asyncio.Task[StepRun]] = field(default_factory=set)

    @property
    def mode(self) -> PolicyMode:
        return PolicyMode.DRY_RUN if self.settings.dry_run else PolicyMode.LIVE


@dataclass(frozen=True)
class StepCall:
    """One call for one step of a stored plan, with the person who approved it, if any."""

    execution: Execution
    stored: StoredPlan
    step: Step | None  # None: the plan has no such step
    approver: str | None

    async def log(self, outcome: AuditOutcome, reason: str = "", result: str = "") -> None:
        """Ids, kinds and codes only. Never a target, a param or a word of the ticket."""
        details = {
            "kind": self.step.kind.value if self.step else "",
            "mode": self.execution.mode.value,
            "approver": self.approver or "",
            "key": idempotency_key(self.stored.plan_hash, self.step.id) if self.step else "",
            "result": result,
        }
        event = AuditEvent(
            event_id=uuid4().hex,
            plan_id=self.stored.plan.plan_id,
            step_id=self.step.id if self.step else None,
            timestamp=self.execution.now(),
            actor="jml-mcp",
            action="execute_step",
            outcome=outcome,
            reason=reason,
            details={key: value for key, value in details.items() if value},
        )
        await self.execution.audit.append(event)

    async def finish(
        self,
        step: Step,
        status: StepStatus,
        outcome: AuditOutcome,
        reason: str = "",
        result: str = "",
    ) -> None:
        """Save the status and write the log. If one fails, the other is still tried."""
        try:
            await self.execution.plans.finish_step(self.stored.plan.plan_id, step.id, status)
        finally:
            await self.log(outcome, reason, result)

    def answer(self, step: Step, status: StepStatus, outcome: ChangeOutcome) -> StepRun:
        return StepRun(
            issue_key=self.stored.plan.issue_key,
            plan_id=self.stored.plan.plan_id,
            step_id=step.id,
            kind=step.kind,
            status=status,
            outcome=outcome,
            mode=self.execution.mode,
        )
