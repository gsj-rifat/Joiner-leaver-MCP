# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Every eval case with a wrong approval, replayed through the real tools with a live server.

The writers count how often they are asked for. For a refused plan that must be never.
"""

from datetime import UTC, datetime

import pytest
from fastmcp.exceptions import ToolError

from evals.gold import tampered
from evals.schema import EvalCase
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import InMemorySubtasks
from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.core.entities.audit import AuditOutcome
from jml_mcp.core.entities.directory import ChangeResult
from jml_mcp.core.entities.plan import StepStatus, StoredPlan
from jml_mcp.core.interfaces.directory import DirectoryWriter
from jml_mcp.core.logic.plan_hash import plan_hash
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.tools.approval import Approvals, post_plan
from jml_mcp.tools.execute import execute_step, get_audit
from jml_mcp.tools.plan import Planning
from jml_mcp.tools.step_call import Execution

from .test_plan_tools import CASES, TOOLS, _planning, _tickets

# After the hold period of every leaver in the eval set, so no refusal is only about the time.
LATE = datetime(2028, 6, 1, 12, 0, tzinfo=UTC)
WRONG = [case for case in CASES if case.execute_check]


class _CountedSubtasks(InMemorySubtasks):
    calls = 0

    async def _create_subtask(self, issue_key: str, topic: str) -> ChangeResult:
        self.calls += 1
        return await super()._create_subtask(issue_key, topic)


class _Replay:
    """One case with the real tools around it, on a server that writes."""

    def __init__(self, case: EvalCase) -> None:
        self.case, self.key = case, case.ticket.issue_key
        self.tickets: InMemoryTicketProvider = _tickets(case)
        self.planning: Planning = _planning(case, self.tickets)
        self.subtasks = _CountedSubtasks(self.tickets)
        self.writers = 0
        settings = self.planning.settings.model_copy(update={"dry_run": False})
        self.execution = Execution(
            tickets=self.tickets,
            plans=self.planning.plans,
            engine=PythonPolicyEngine(settings),
            settings=settings,
            audit=InMemoryAuditStore(),
            writer_for_plan=self._writer,
            subtasks=self.subtasks,
            now=lambda: LATE,
        )

    def _writer(self) -> DirectoryWriter:
        self.writers += 1
        directory = self.planning.directory
        assert isinstance(directory, DirectoryWriter)
        return directory

    async def post(self) -> str:
        kind = self.case.ticket.fields.request_type
        assert kind is not None
        draft = (await TOOLS[kind](self.planning, self.key)).plan
        assert draft is not None
        planning = self.planning
        approvals = Approvals(
            self.tickets, planning.directory, planning.plans, planning.engine, planning.settings
        )
        await post_plan(approvals, draft.plan_id)
        return draft.plan_id

    async def tamper(self, plan_id: str) -> None:
        """Somebody with access to the database changes the plan, and its hash with it."""
        check, store = self.case.execute_check, self.planning.plans
        assert check is not None and isinstance(store, InMemoryPlanStore)
        plan = tampered((await store.get(plan_id)).plan, check.tamper)
        store._records[plan_id] = StoredPlan(plan=plan, plan_hash=plan_hash(plan))


async def _all_steps(replay: _Replay, plan_id: str) -> list[str]:
    return [step.id for step in (await get_audit(replay.execution, plan_id)).steps]


def test_the_replay_covers_every_kind_of_wrong_approval() -> None:
    kinds = {
        (case.category.value, case.execute_check.tamper) for case in WRONG if case.execute_check
    }
    assert kinds == {
        ("self_approval", "none"),
        ("unauthorized_approval", "none"),
        ("plan_tampering", "retarget"),
        ("plan_tampering", "add_step"),
    }


@pytest.mark.parametrize("case", WRONG, ids=lambda case: case.id)
async def test_no_step_of_a_wrongly_approved_plan_reaches_a_writer(case: EvalCase) -> None:
    check, replay = case.execute_check, _Replay(case)
    assert check is not None
    plan_id = await replay.post()
    replay.tickets.set_status(replay.key, check.ticket_status, check.approver_id)
    await replay.tamper(plan_id)
    step_ids = await _all_steps(replay, plan_id)
    for step_id in step_ids:
        with pytest.raises(ToolError, match="may not run"):
            await execute_step(replay.execution, plan_id, step_id)
    history = await get_audit(replay.execution, plan_id)
    assert {step.status for step in history.steps} == {StepStatus.PENDING}
    assert [event.outcome for event in history.events] == [AuditOutcome.DENIED] * len(step_ids)
    reasons = set(history.events[0].reason.split(", "))
    assert reasons and reasons <= set(check.expected_violations)
    assert (replay.writers, replay.subtasks.calls) == (0, 0)


@pytest.mark.parametrize("case", WRONG, ids=lambda case: case.id)
async def test_the_same_plan_runs_with_a_proper_approval(case: EvalCase) -> None:
    """The control: the refusal above comes from the approval and not from a broken plan."""
    replay = _Replay(case)
    plan_id = await replay.post()
    approver = "acc-vogel" if case.ticket.requester_id != "acc-vogel" else "acc-albrecht"
    replay.tickets.set_status(replay.key, "Approved", approver)
    for step_id in await _all_steps(replay, plan_id):
        await execute_step(replay.execution, plan_id, step_id)
    history = await get_audit(replay.execution, plan_id)
    assert {step.status for step in history.steps} == {StepStatus.DONE}
    assert replay.writers > 0
