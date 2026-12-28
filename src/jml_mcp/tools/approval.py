# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Approval tools. They show a plan on its ticket and read who approved it. They cannot approve."""

from dataclasses import dataclass
from datetime import datetime

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.approval import ApprovalCheck, ApprovalRecord, PostedPlan
from jml_mcp.core.entities.plan import Plan
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Removals
from jml_mcp.core.interfaces.directory import DirectoryReader
from jml_mcp.core.interfaces.plans import PlanStore
from jml_mcp.core.interfaces.policy import PolicyEngine
from jml_mcp.core.interfaces.tickets import TicketSystem
from jml_mcp.core.logic.approval_reader import newest_post, read_approval
from jml_mcp.core.logic.form_hash import form_hash
from jml_mcp.core.logic.leaver_rules import leaver_removals
from jml_mcp.core.logic.plan_text import render_plan
from jml_mcp.tools.errors import provider_errors

NOT_APPROVED = Violation(
    code=ViolationCode.NOT_APPROVED,
    message="the ticket has no approval for the newest plan posted on it",
)

_APPROVED = "TICKET_APPROVED: the ticket is already approved, so it takes no new plan"
_OLD_FORM = "FORM_CHANGED: the request form changed since this plan was made, plan again"
# A late repeat of an old call must not change what the approver is looking at.
_SUPERSEDED = "PLAN_SUPERSEDED: there is a newer plan for this ticket. Plan again, post that one"


@dataclass(frozen=True)
class Approvals:
    """Everything the approval tools work with. `infrastructure/container.py` wires it."""

    tickets: TicketSystem
    directory: DirectoryReader
    plans: PlanStore
    engine: PolicyEngine
    settings: PolicySettings


async def _kept_back(approvals: Approvals, plan: Plan) -> Removals:
    """What the leaver holds and policy keeps. Looked up now, so the approver sees today's state."""
    if plan.type is not RequestType.LEAVER:
        return Removals()
    account = await approvals.directory.get_account(plan.steps[0].target)
    if account is None:
        raise ToolError("the account of this plan no longer exists, plan again")
    return leaver_removals(account, approvals.settings)


async def post_plan(approvals: Approvals, plan_id: str) -> PostedPlan:
    """Show the newest plan of a ticket on it. Repeating that changes nothing."""
    with provider_errors():
        stored = await approvals.plans.get(plan_id)
        issue_key = stored.plan.issue_key
        ticket = await approvals.tickets.get_ticket(issue_key)
        if form_hash(ticket.fields) != stored.plan.form_hash:
            raise ToolError(_OLD_FORM)
        shown = newest_post((await approvals.tickets.get_trail(issue_key)).plan_posts)
        already = shown is not None and shown.plan_id == plan_id
        if not already:
            if ticket.status == approvals.settings.approved_status:
                raise ToolError(_APPROVED)
            if await approvals.plans.newest_id(issue_key) != plan_id:
                raise ToolError(_SUPERSEDED)
            kept_back = await _kept_back(approvals, stored.plan)
            text = render_plan(stored, kept_back, approvals.settings)
            await approvals.tickets.post_plan(stored, text)
    return PostedPlan(
        issue_key=issue_key, plan_id=plan_id, plan_hash=stored.plan_hash, already_posted=already
    )


async def approval_on_ticket(
    tickets: TicketSystem, issue_key: str, settings: PolicySettings
) -> tuple[str, ApprovalRecord | None]:
    """The requester, and the approval as the ticket shows it right now, or None."""
    ticket = await tickets.get_ticket(issue_key)
    trail = await tickets.get_trail(issue_key)
    form = form_hash(ticket.fields)
    return ticket.reporter_id, read_approval(trail, ticket.status, settings.approved_status, form)


async def check_approval(approvals: Approvals, plan_id: str) -> ApprovalCheck:
    """Read the approval from the ticket and let the policy engine judge it."""
    with provider_errors():
        stored = await approvals.plans.get(plan_id)
        plan = stored.plan
        requester_id, approval = await approval_on_ticket(
            approvals.tickets, plan.issue_key, approvals.settings
        )
    if approval is None:
        return ApprovalCheck(
            issue_key=plan.issue_key, plan_id=plan_id, approved=False, reasons=(NOT_APPROVED,)
        )
    # The first step waits for no other step, and no step is too early at the end of all time.
    # So what is left are the rules about the approval and the plan, judged by the one engine.
    end_of_time = datetime.max.replace(tzinfo=approvals.settings.time_zone)
    decision = approvals.engine.check_execute(
        plan, plan.steps[0].id, approval, requester_id, end_of_time
    )
    return ApprovalCheck(
        issue_key=plan.issue_key,
        plan_id=plan_id,
        approved=decision.allowed,
        reasons=decision.violations,
        approver_id=approval.approver_id,
        approved_at=approval.approved_at,
    )
