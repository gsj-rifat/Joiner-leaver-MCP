from jml_mcp.core.entities.plan import Plan, Step, StepStatus
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.step_kinds import GROUP_KINDS, ISSUE_TARGET_KINDS, ROLE_SCOPED_KINDS
from jml_mcp.core.logic.upn import is_valid_upn


def role_violations(step: Step, role: str | None, settings: PolicySettings) -> list[Violation]:
    """What a step gives must be in the row of the plan's role, not just anywhere in the company."""
    if step.kind not in ROLE_SCOPED_KINDS:
        return []
    grant = settings.role_grants.get(role) if role is not None else None
    if grant is None:
        message, code = "the plan has no role the policy knows", ViolationCode.ROLE_UNKNOWN
        return [Violation(code=code, message=message, step_id=step.id)]
    group = step.params.get("group")
    if group in settings.group_allowlist and group not in grant.groups:
        message, code = "group is not granted to this role", ViolationCode.GROUP_NOT_IN_ROLE
        return [Violation(code=code, message=message, step_id=step.id)]
    return []


def static_violations(step: Step, role: str | None, settings: PolicySettings) -> list[Violation]:
    """Checks that depend only on the step and the plan's role, so they also run on validation."""
    found = role_violations(step, role, settings)
    needs_upn = step.kind not in ISSUE_TARGET_KINDS
    if needs_upn and not is_valid_upn(step.target, settings.upn_domain):
        found.append(
            Violation(
                code=ViolationCode.INVALID_UPN,
                message=f"target is not a valid {settings.upn_domain} UPN",
                step_id=step.id,
            )
        )
    if step.kind in GROUP_KINDS and step.params.get("group") not in settings.group_allowlist:
        found.append(
            Violation(
                code=ViolationCode.GROUP_NOT_ALLOWED,
                message="group is not on the allowlist",
                step_id=step.id,
            )
        )
    return found


def dependency_violations(plan: Plan, step: Step) -> list[Violation]:
    """Every step this one depends on must be done."""
    status = {other.id: other.status for other in plan.steps}
    return [
        Violation(
            code=ViolationCode.DEPENDENCY_NOT_DONE,
            message=f"dependency {dependency} is not done",
            step_id=step.id,
        )
        for dependency in step.depends_on
        if status[dependency] is not StepStatus.DONE
    ]
