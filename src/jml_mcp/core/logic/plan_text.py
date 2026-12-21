# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.plan import Plan, Step, StoredPlan
from jml_mcp.core.entities.policy import PolicySettings
from jml_mcp.core.entities.subject import Removals
from jml_mcp.core.logic.step_kinds import ROLLBACK_KIND
from jml_mcp.core.logic.ticket_text import one_line
from jml_mcp.core.logic.timing_rules import company_time_text, earliest_start

_VALUE_LIMIT = 200


def _step_line(number: int, step: Step, plan: Plan, settings: PolicySettings) -> str:
    start = earliest_start(step, plan, settings)
    parts = [step.target, *step.params.values()]
    if start is not None:
        parts.append(f"not before {company_time_text(start, settings.time_zone)}")
    if step.kind not in ROLLBACK_KIND:
        parts.append("cannot be rolled back")
    return f"{number}. {step.kind}: " + ", ".join(one_line(part, _VALUE_LIMIT) for part in parts)


def render_plan(stored: StoredPlan, kept_back: Removals, settings: PolicySettings) -> str:
    """The comment an approver reads. Built from the stored plan, never by the agent."""
    plan = stored.plan
    lines = [f"Plan for this {plan.type} request ({plan.plan_id})"]
    if settings.dry_run:
        lines.append("DRY RUN: the server is set to change nothing, even after an approval.")
    facts = {
        "Role": plan.role,
        "First working day": plan.start_date,
        "Last working day": plan.end_date,
    }
    lines += [f"{label}: {value}" for label, value in facts.items() if value is not None]
    lines += ["", "Steps:"]
    lines += [_step_line(n, step, plan, settings) for n, step in enumerate(plan.steps, start=1)]
    kept = [f"- group {one_line(group, _VALUE_LIMIT)}" for group in kept_back.blocked_groups]
    kept += [f"- licence {one_line(sku, _VALUE_LIMIT)}" for sku in kept_back.blocked_licenses]
    if kept:
        lines += ["", "Not removed by this plan, somebody has to handle it:", *kept]
    lines += [
        "",
        "Please compare the plan with the text of the ticket. Moving the ticket to "
        f"{settings.approved_status} approves exactly this plan and nothing else.",
        f"Plan hash: {stored.plan_hash}",
    ]
    return "\n".join(lines)
