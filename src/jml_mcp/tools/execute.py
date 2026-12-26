# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The tools that execute an approved plan. The policy engine decides, for every single step."""

import asyncio

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.audit import AuditOutcome
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.core.entities.execution import PlanHistory, StepRun, StepState
from jml_mcp.core.entities.plan import Step, StepKind, StepStatus
from jml_mcp.core.entities.policy import PolicyMode, Violation
from jml_mcp.core.interfaces.audit import AuditError
from jml_mcp.core.interfaces.plans import PlanStoreError
from jml_mcp.core.logic.step_dispatch import apply_plan_step
from jml_mcp.core.logic.timing_rules import not_before
from jml_mcp.tools.approval import NOT_APPROVED, approval_on_ticket
from jml_mcp.tools.errors import change_errors, provider_errors
from jml_mcp.tools.step_call import Execution, StepCall

_EXISTS = "the account already exists. A person has to check it, then plan the ticket again"
_NOT_RECORDED = "the change was made but could not be recorded. A person has to check this step"


async def _refuse(call: StepCall, violations: tuple[Violation, ...]) -> ToolError:
    await call.log(AuditOutcome.DENIED, ", ".join(violation.code for violation in violations))
    reasons = "; ".join(f"{violation.code}: {violation.message}" for violation in violations)
    return ToolError(f"the step may not run. {reasons}")


async def _allowed_call(execution: Execution, plan_id: str, step_id: str) -> tuple[StepCall, Step]:
    """Read plan and approval afresh and ask the engine. A refusal is logged, then raised."""
    stored = await execution.plans.get(plan_id)
    step = next((step for step in stored.plan.steps if step.id == step_id), None)
    requester_id, approval = await approval_on_ticket(
        execution.tickets, stored.plan.issue_key, execution.settings
    )
    call = StepCall(execution, stored, step, approval.approver_id if approval else None)
    if approval is None:
        raise await _refuse(call, (NOT_APPROVED,))
    decision = execution.engine.check_execute(
        stored.plan, step_id, approval, requester_id, execution.now()
    )
    if step is None or not decision.allowed:
        raise await _refuse(call, decision.violations)
    return call, step


async def _change(call: StepCall, step: Step) -> StepRun:
    """Reserve the step, then make its change. The log entry comes first: no entry, no change."""
    execution = call.execution
    await execution.plans.claim_step(call.stored.plan.plan_id, step.id, step.status)
    try:
        await call.log(AuditOutcome.ALLOWED)
        result = await apply_plan_step(
            call.stored.plan, step, execution.writer_for_plan(), execution.subtasks
        )
    except Exception as error:
        # The change may still have happened, for example if only the answer was lost.
        await call.finish(step, StepStatus.FAILED, AuditOutcome.ERROR, type(error).__name__)
        raise
    if step.kind is StepKind.CREATE_USER and result.outcome is ChangeOutcome.ALREADY_DONE:
        # It may be somebody else's account, so this plan must not give it any access.
        await call.finish(step, StepStatus.BLOCKED, AuditOutcome.ERROR, "ACCOUNT_EXISTS")
        raise ToolError(_EXISTS)
    dry_run = execution.mode is PolicyMode.DRY_RUN
    status = StepStatus.SIMULATED if dry_run else StepStatus.DONE
    try:
        await call.finish(step, status, AuditOutcome.DONE, result=result.outcome.value)
    except (PlanStoreError, AuditError):
        raise ToolError(_NOT_RECORDED) from None
    return call.answer(step, status, result.outcome)


async def execute_step(execution: Execution, plan_id: str, step_id: str) -> StepRun:
    """Run one step of an approved plan. Repeating a step that ran changes nothing."""
    with provider_errors():
        call, step = await _allowed_call(execution, plan_id, step_id)
        if step.status is StepStatus.DONE:
            return call.answer(step, step.status, ChangeOutcome.ALREADY_DONE)
        if step.status is StepStatus.SIMULATED and execution.mode is PolicyMode.DRY_RUN:
            return call.answer(step, step.status, ChangeOutcome.SIMULATED)
        if step.status is StepStatus.BLOCKED:
            raise ToolError(_EXISTS)
        # Its own task: a caller that goes away must not stop it between reserving and recording.
        task = asyncio.create_task(_change(call, step))
        execution.running.add(task)
        task.add_done_callback(execution.running.discard)
        with change_errors():
            return await asyncio.shield(task)


async def get_audit(execution: Execution, plan_id: str) -> PlanHistory:
    """The status of every step and everything `execute_step` logged for this plan."""
    with provider_errors():
        plan = (await execution.plans.get(plan_id)).plan
        events = await execution.audit.events(plan_id)
    steps = tuple(
        StepState(
            **step.model_dump(include={"id", "kind", "status", "depends_on"}),
            not_before=not_before(step, plan, execution.settings),
        )
        for step in plan.steps
    )
    return PlanHistory(
        plan_id=plan_id,
        issue_key=plan.issue_key,
        mode=execution.mode,
        server_time=execution.now(),
        steps=steps,
        events=events,
    )
