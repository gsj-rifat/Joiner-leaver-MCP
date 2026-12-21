# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.plan import Step, StepKind
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.step_kinds import ROLE_SCOPED_KINDS


def _violation(step: Step, code: ViolationCode, message: str) -> list[Violation]:
    return [Violation(code=code, message=message, step_id=step.id)]


def role_violations(step: Step, role: str | None, settings: PolicySettings) -> list[Violation]:
    """What a step gives must be in the row of the plan's role, not just anywhere in the company.

    A group that is not on the company allowlist at all is reported by the group check, once.
    """
    if step.kind not in ROLE_SCOPED_KINDS:
        return []
    grant = settings.role_grants.get(role) if role is not None else None
    if grant is None:
        return _violation(step, ViolationCode.ROLE_UNKNOWN, "the plan has no role the policy knows")
    if step.kind is StepKind.ASSIGN_LICENSE and step.params.get("sku") != grant.license:
        return _violation(step, ViolationCode.LICENSE_NOT_ALLOWED, "licence is not this role's")
    group = step.params.get("group")
    if group in settings.group_allowlist and group not in grant.groups:
        return _violation(step, ViolationCode.GROUP_NOT_IN_ROLE, "group is not this role's")
    return []
