# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Plan tools. They read the ticket and the directory, and store a plan. They change no account."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix
from jml_mcp.core.entities.draft import DraftStep, PlanAnswer, PlanDraft
from jml_mcp.core.entities.plan import Plan, Step, StoredPlan
from jml_mcp.core.entities.policy import PolicySettings
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Joiner, Leaver, Removals
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.directory import DirectoryReader
from jml_mcp.core.interfaces.plans import PlanStore
from jml_mcp.core.interfaces.policy import PolicyEngine
from jml_mcp.core.interfaces.tickets import TicketProvider
from jml_mcp.core.logic.form_hash import form_hash
from jml_mcp.core.logic.joiner_rules import resolve_joiner
from jml_mcp.core.logic.leaver_rules import leaver_removals, resolve_leaver
from jml_mcp.core.logic.person_name import account_upn
from jml_mcp.core.logic.plan_steps import joiner_steps, leaver_steps
from jml_mcp.core.logic.step_kinds import ROLLBACK_KIND
from jml_mcp.core.logic.timing_rules import earliest_start
from jml_mcp.tools.errors import provider_errors
from jml_mcp.tools.read import checked_key


@dataclass(frozen=True)
class Planning:
    """Everything the plan tools work with. `infrastructure/container.py` wires it."""

    tickets: TicketProvider
    directory: DirectoryReader
    plans: PlanStore
    engine: PolicyEngine
    matrix: RoleMatrix
    policy: OrgPolicy
    settings: PolicySettings
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    new_id: Callable[[], str] = lambda: f"plan-{uuid4().hex}"


async def _ticket_for(planning: Planning, issue_key: str, wanted: RequestType) -> Ticket:
    """A form of the other type is the caller's mistake, so the requester is not asked about it."""
    ticket = await planning.tickets.get_ticket(checked_key(issue_key))
    actual = ticket.fields.request_type
    if actual not in (None, wanted):
        raise ToolError(f"{issue_key} is a {actual} request, use plan_{actual}")
    return ticket


async def _store(
    planning: Planning, ticket: Ticket, person: Joiner | Leaver, steps: tuple[Step, ...]
) -> StoredPlan:
    """Save the plan, but only if the policy engine finds nothing wrong with it."""
    if isinstance(person, Joiner):
        kind, start, end = RequestType.JOINER, person.start_date, person.end_date
    else:
        kind, start, end = RequestType.LEAVER, None, person.last_day
    plan = Plan(
        plan_id=planning.new_id(),
        issue_key=ticket.issue_key,
        type=kind,
        role=person.role,
        start_date=start,
        end_date=end,
        form_hash=form_hash(ticket.fields),
        steps=steps,
        created_at=planning.now(),
    )
    violations = planning.engine.validate_plan(plan)
    if violations:
        codes = ", ".join(sorted({violation.code.value for violation in violations}))
        raise ToolError(f"the policy rejects this plan: {codes}")
    return await planning.plans.save(plan)


def _not_before(step: Step, plan: Plan, settings: PolicySettings) -> datetime | None:
    start = earliest_start(step, plan, settings)
    return start.replace(tzinfo=settings.time_zone) if start else None


def _draft(planning: Planning, stored: StoredPlan, removals: Removals) -> PlanDraft:
    plan = stored.plan
    return PlanDraft(
        plan_id=plan.plan_id,
        plan_hash=stored.plan_hash,
        type=plan.type,
        role=plan.role,
        start_date=plan.start_date,
        end_date=plan.end_date,
        steps=tuple(
            DraftStep(
                **step.model_dump(exclude={"status"}),
                reversible=step.kind in ROLLBACK_KIND,
                not_before=_not_before(step, plan, planning.settings),
            )
            for step in plan.steps
        ),
        not_removed_groups=removals.blocked_groups,
        not_removed_licenses=removals.blocked_licenses,
    )


async def plan_joiner(planning: Planning, issue_key: str) -> PlanAnswer:
    """Plan the new account from the request form, or return what the requester has to settle."""
    domain, matrix = planning.policy.upn_domain, planning.matrix
    with provider_errors():
        ticket = await _ticket_for(planning, issue_key, RequestType.JOINER)
        upn = account_upn(ticket.fields.person_name or "", domain)
        existing = await planning.directory.get_account(upn) if upn else None
        joiner = resolve_joiner(ticket.fields, matrix, domain, existing)
        if not isinstance(joiner, Joiner):
            return PlanAnswer(issue_key=ticket.issue_key, questions=joiner)
        role, location = matrix.roles[joiner.role], planning.policy.usage_location
        steps = joiner_steps(joiner, role, location, ticket.issue_key)
        stored = await _store(planning, ticket, joiner, steps)
    draft = _draft(planning, stored, Removals())
    return PlanAnswer(issue_key=ticket.issue_key, plan=draft)


async def plan_leaver(planning: Planning, issue_key: str) -> PlanAnswer:
    """Plan the offboarding of one certain account, or return what has to be settled first."""
    with provider_errors():
        ticket = await _ticket_for(planning, issue_key, RequestType.LEAVER)
        name = ticket.fields.person_name
        matches = await planning.directory.find_by_name(name) if name else ()
        leaver = resolve_leaver(ticket.fields, planning.matrix, matches)
        if not isinstance(leaver, Leaver):
            return PlanAnswer(issue_key=ticket.issue_key, questions=leaver)
        removals = leaver_removals(leaver.account, planning.settings)
        role = planning.matrix.roles[leaver.role] if leaver.role else None
        steps = leaver_steps(leaver, removals, role, ticket.issue_key)
        stored = await _store(planning, ticket, leaver, steps)
    draft = _draft(planning, stored, removals)
    return PlanAnswer(issue_key=ticket.issue_key, plan=draft)
