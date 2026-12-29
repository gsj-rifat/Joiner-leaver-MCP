# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What to do next with a plan, decided from what the server says right now. No I/O, no model."""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime

from jml_mcp.agent.state import NextMove, WaitFor
from jml_mcp.core.entities.approval import ApprovalCheck
from jml_mcp.core.entities.execution import PlanHistory, StepState
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.entities.policy import ViolationCode
from jml_mcp.core.interfaces.request_server import RefusalCode
from jml_mcp.core.logic.plan_progress import is_settled, settled_statuses

_RUNNABLE = {StepStatus.PENDING, StepStatus.FAILED, StepStatus.SIMULATED}
_REPLAN = {RefusalCode.FORM_CHANGED, RefusalCode.PLAN_SUPERSEDED}


@dataclass(frozen=True)
class Decision:
    move: NextMove
    step_id: str | None = None
    wait_for: WaitFor = "approval"
    until: datetime | None = None
    report: bool = False  # whether the ticket should say where the plan stands


def _open_steps(history: PlanHistory) -> list[StepState]:
    settled = settled_statuses(history.mode)
    return [step for step in history.steps if step.status not in settled]


def _held_by_time(history: PlanHistory) -> dict[str, datetime]:
    """Open steps that only need time: theirs has not come, or that of a step they depend on."""
    held: dict[str, datetime] = {}
    still_open = {step.id: step for step in _open_steps(history)}
    for step in still_open.values():  # the steps a step depends on come first
        needs = [name for name in step.depends_on if name in still_open]
        times = [held[name] for name in needs if name in held]
        if step.not_before is not None and step.not_before > history.server_time:
            times.append(step.not_before)
        if times and all(name in held for name in needs):
            held[step.id] = max(times)
    return held


def _after_approval(history: PlanHistory, tried: Collection[str], started: bool) -> Decision:
    settled = {step.id for step in history.steps} - {step.id for step in _open_steps(history)}
    held = _held_by_time(history)
    for step in _open_steps(history):
        ready = step.status in _RUNNABLE and step.id not in tried and step.id not in held
        if ready and set(step.depends_on) <= settled:
            return Decision("run", step_id=step.id)
    if held:
        return Decision("wait", wait_for="time", until=min(held.values()), report=started)
    return Decision("wait", wait_for="person", report=True)


def decide(
    check: ApprovalCheck,
    history: PlanHistory,
    refused: RefusalCode | None,
    tried: Collection[str],
) -> Decision:
    """`refused` is why the server would not show this plan on its ticket, if it refused."""
    started = any(step.status is not StepStatus.PENDING for step in history.steps)
    if is_settled(history):
        return Decision("finish", report=True)
    if check.approved:
        return _after_approval(history, tried, started)
    if {reason.code for reason in check.reasons} != {ViolationCode.NOT_APPROVED}:
        return Decision("wait", wait_for="person", report=True)
    if refused in _REPLAN:
        return Decision("replan")
    if refused is not None:
        return Decision("wait", wait_for="person", report=started)
    return Decision("wait", wait_for="approval", report=started)
