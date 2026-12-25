# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from jml_mcp.core.entities.plan import Plan, Step, StepKind
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.step_kinds import ACCESS_REMOVING_KINDS


def earliest_start(step: Step, plan: Plan, settings: PolicySettings) -> datetime | None:
    """The first moment a step may run, or None if it may run as soon as the plan is approved.

    It is company time without a zone. Access goes at the cutoff on the last working day, the
    licence on the day the hold period is over, but never before the access. A joiner plan does
    not wait: the account is prepared before the start date and stays disabled (ADR-011).
    """
    if step.kind not in ACCESS_REMOVING_KINDS or plan.end_date is None:
        return None
    cutoff = datetime.combine(plan.end_date, settings.leaver_cutoff)
    if step.kind is not StepKind.REMOVE_LICENSE:
        return cutoff
    hold = timedelta(days=settings.hold_period_days)
    if plan.end_date > date.max - hold:
        return datetime.max
    return max(cutoff, datetime.combine(plan.end_date + hold, time.min))


def not_before(step: Step, plan: Plan, settings: PolicySettings) -> datetime | None:
    """The same moment for people and programs outside the engine, with the company's zone."""
    start = earliest_start(step, plan, settings)
    return start.replace(tzinfo=settings.time_zone) if start else None


def company_time_text(moment: datetime, zone: ZoneInfo) -> str:
    return f"{moment:%Y-%m-%d %H:%M} ({zone.key})"


def timing_violations(
    step: Step, plan: Plan, settings: PolicySettings, local_now: datetime
) -> list[Violation]:
    start = earliest_start(step, plan, settings)
    if start is None or local_now >= start:
        return []
    message = f"step may not run before {company_time_text(start, settings.time_zone)}"
    return [Violation(code=ViolationCode.TOO_EARLY, message=message, step_id=step.id)]
