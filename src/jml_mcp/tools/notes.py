# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Tools that write the questions and the result of a request on its ticket. They change no account.

The caller says at most which form fields the text contradicts. The server writes every word.
"""

from collections.abc import Collection

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.note import PostedNote
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Joiner, Leaver, Question, QuestionCode
from jml_mcp.core.entities.ticket import FormField, TicketFields
from jml_mcp.core.logic.form_hash import form_hash
from jml_mcp.core.logic.note_text import marker, render_questions, render_result
from jml_mcp.core.logic.plan_progress import is_settled
from jml_mcp.core.logic.questions import ask
from jml_mcp.tools.approval import Approvals, check_approval
from jml_mcp.tools.errors import provider_errors
from jml_mcp.tools.execute import get_audit
from jml_mcp.tools.plan import Planning
from jml_mcp.tools.read import checked_key
from jml_mcp.tools.step_call import Execution
from jml_mcp.tools.subjects import find_joiner, find_leaver


async def _own_questions(planning: Planning, fields: TicketFields) -> tuple[Question, ...]:
    """What the plan tool of this type would ask. Without a type only the type is asked for."""
    if fields.request_type is None:
        return (ask(QuestionCode.REQUEST_TYPE),)
    found: Joiner | Leaver | tuple[Question, ...]
    if fields.request_type is RequestType.JOINER:
        domain = planning.policy.upn_domain
        found = await find_joiner(planning.directory, planning.matrix, domain, fields)
    else:
        found = await find_leaver(planning.directory, planning.matrix, fields)
    return found if isinstance(found, tuple) else ()


async def post_questions(
    planning: Planning,
    approvals: Approvals,
    issue_key: str,
    contradicts: Collection[FormField],
    other_topic: bool,
) -> PostedNote:
    """Ask the requester. The server adds what its own rules have to ask about the form."""
    with provider_errors():
        ticket = await approvals.tickets.get_ticket(checked_key(issue_key))
        fields = ticket.fields
        named = tuple(field for field in FormField if field in contradicts)
        if any(getattr(fields, field.value) is None for field in named):
            raise ToolError("FIELD_BLANK: a field without a value cannot contradict the text")
        questions = () if other_topic else await _own_questions(planning, fields)
        if not (questions or named or other_topic):
            raise ToolError("NOTHING_TO_ASK: the form is complete and no contradiction is named")
        codes = tuple(question.code for question in questions)
        note = marker("questions", form_hash(fields), codes, named, other_topic)
        text = render_questions(questions, named, fields, other_topic)
        added = await approvals.tickets.post_note(ticket.issue_key, note, text)
    return PostedNote(issue_key=ticket.issue_key, already_posted=not added, questions=codes)


async def post_result(approvals: Approvals, execution: Execution, plan_id: str) -> PostedNote:
    """Show on the ticket where a plan stands. The same state again posts nothing."""
    history, check = await get_audit(execution, plan_id), await check_approval(approvals, plan_id)
    with provider_errors():
        trail = await approvals.tickets.get_trail(history.issue_key)
        if all(post.plan_id != plan_id for post in trail.plan_posts):
            raise ToolError("NOT_POSTED: this plan was never shown on its ticket")
        # A finished plan needs no approval any more, so closing the ticket is no news.
        reasons = () if is_settled(history) else tuple(reason.code for reason in check.reasons)
        statuses = tuple(step.status for step in history.steps)
        note = marker("result", plan_id, history.mode, statuses, reasons)
        text = render_result(history, check, execution.settings)
        added = await approvals.tickets.post_note(history.issue_key, note, text)
    return PostedNote(issue_key=history.issue_key, already_posted=not added)
