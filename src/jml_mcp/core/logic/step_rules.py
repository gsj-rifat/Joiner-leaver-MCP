# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.plan import Plan, Step, StepStatus
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.param_rules import shape_violations, value_violations
from jml_mcp.core.logic.role_rules import role_violations
from jml_mcp.core.logic.step_kinds import GROUP_KINDS, ISSUE_TARGET_KINDS, KINDS_BY_TYPE
from jml_mcp.core.logic.upn import is_valid_upn


def _violation(step: Step, code: ViolationCode, message: str) -> Violation:
    return Violation(code=code, message=message, step_id=step.id)


def static_violations(step: Step, plan: Plan, settings: PolicySettings) -> list[Violation]:
    """Checks on the step and its plan's type and role alone, so they also run on validation.

    A step with the wrong params is reported as that alone: its values cannot be judged.
    """
    found: list[Violation] = []
    if step.kind not in KINDS_BY_TYPE[plan.type]:
        message = f"a {plan.type} plan cannot hold a {step.kind} step"
        found.append(_violation(step, ViolationCode.KIND_NOT_IN_PLAN_TYPE, message))
    if step.kind not in ISSUE_TARGET_KINDS and not is_valid_upn(step.target, settings.upn_domain):
        message = f"target is not a valid {settings.upn_domain} UPN"
        found.append(_violation(step, ViolationCode.INVALID_UPN, message))
    shape = shape_violations(step)
    if shape:
        return found + shape
    if step.kind in GROUP_KINDS and step.params["group"] not in settings.group_allowlist:
        message = "group is not on the allowlist"
        found.append(_violation(step, ViolationCode.GROUP_NOT_ALLOWED, message))
    return found + role_violations(step, plan.role, settings) + value_violations(step, settings)


def dependency_violations(plan: Plan, step: Step, settings: PolicySettings) -> list[Violation]:
    """Every step this one depends on must be done. A simulated one counts in dry run only."""
    finished = {StepStatus.DONE} | ({StepStatus.SIMULATED} if settings.dry_run else set())
    status = {other.id: other.status for other in plan.steps}
    return [
        _violation(step, ViolationCode.DEPENDENCY_NOT_DONE, f"dependency {dependency} is not done")
        for dependency in step.depends_on
        if status[dependency] not in finished
    ]
