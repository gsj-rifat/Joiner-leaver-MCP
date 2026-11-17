from jml_mcp.core.entities.plan import Plan, Step, StepStatus
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.step_kinds import GROUP_KINDS, ISSUE_TARGET_KINDS
from jml_mcp.core.logic.upn import is_valid_upn


def static_violations(step: Step, settings: PolicySettings) -> list[Violation]:
    """Checks that depend only on the step itself, so they also run when a plan is validated."""
    found: list[Violation] = []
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
