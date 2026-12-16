from datetime import date, timedelta

from jml_mcp.core.entities.plan import Plan, Step, StepKind
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.step_kinds import ACCESS_REMOVING_KINDS


def earliest_day(step: Step, plan: Plan, settings: PolicySettings) -> date | None:
    """The first day a step may run, or None if it may run as soon as the plan is approved.

    Access goes on the last working day, the licence after the hold period. A joiner plan does
    not wait: the account is prepared before the start date and stays disabled (ADR-011).
    """
    if step.kind not in ACCESS_REMOVING_KINDS or plan.end_date is None:
        return None
    if step.kind is not StepKind.REMOVE_LICENSE:
        return plan.end_date
    hold = timedelta(days=settings.hold_period_days)
    return plan.end_date + hold if plan.end_date <= date.max - hold else date.max


def timing_violations(
    step: Step, plan: Plan, settings: PolicySettings, today: date
) -> list[Violation]:
    day = earliest_day(step, plan, settings)
    if day is None or today >= day:
        return []
    message = f"step may not run before {day.isoformat()}"
    return [Violation(code=ViolationCode.TOO_EARLY, message=message, step_id=step.id)]
