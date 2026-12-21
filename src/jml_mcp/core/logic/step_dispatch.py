# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Awaitable, Callable

from jml_mcp.core.entities.directory import ChangeResult
from jml_mcp.core.entities.plan import Plan, Step, StepKind
from jml_mcp.core.interfaces.directory import DirectoryWriter
from jml_mcp.core.interfaces.subtasks import SubtaskWriter
from jml_mcp.core.logic.step_kinds import PARAM_KEY

# The kinds that take their one param as the argument, and the kinds that take none.
_WITH_VALUE: dict[StepKind, Callable[[DirectoryWriter, str, str], Awaitable[ChangeResult]]] = {
    StepKind.CREATE_USER: DirectoryWriter.create_user,
    StepKind.SET_USAGE_LOCATION: DirectoryWriter.set_usage_location,
    StepKind.ADD_GROUP: DirectoryWriter.add_group,
    StepKind.REMOVE_GROUP: DirectoryWriter.remove_group,
    StepKind.ASSIGN_LICENSE: DirectoryWriter.assign_license,
    StepKind.REMOVE_LICENSE: DirectoryWriter.remove_license,
}
_WITHOUT_VALUE: dict[StepKind, Callable[[DirectoryWriter, str], Awaitable[ChangeResult]]] = {
    StepKind.DISABLE_USER: DirectoryWriter.disable_user,
    StepKind.REVOKE_SESSIONS: DirectoryWriter.revoke_sessions,
}


class BadStep(ValueError):
    """The step cannot be run as a directory call. This is a bug in the caller, not in the data."""


async def apply_step(writer: DirectoryWriter, step: Step) -> ChangeResult:
    """Make the one directory call a step stands for. It checks no policy: the engine does that."""
    if step.kind in _WITHOUT_VALUE:
        return await _WITHOUT_VALUE[step.kind](writer, step.target)
    if step.kind not in _WITH_VALUE:
        raise BadStep(f"{step.kind.value} is not a directory step")
    value = step.params.get(PARAM_KEY[step.kind])
    if value is None:
        raise BadStep(f"{step.kind.value} is missing its param")
    return await _WITH_VALUE[step.kind](writer, step.target, value)


async def apply_plan_step(
    plan: Plan, step: Step, writer: DirectoryWriter, subtasks: SubtaskWriter
) -> ChangeResult:
    """Make the one change of any step, in the system it belongs to. As above: no policy here."""
    if step.kind is not StepKind.CREATE_SUBTASK:
        return await apply_step(writer, step)
    topic = step.params.get(PARAM_KEY[step.kind])
    if topic is None or step.target != plan.issue_key:
        raise BadStep("a sub-task needs a topic and belongs to the ticket of its plan")
    return await subtasks.create_subtask(plan.issue_key, topic)
