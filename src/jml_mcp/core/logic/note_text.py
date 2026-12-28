# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The comments of the server that are no plan. Every word comes from here, none from an agent."""

import hashlib
import json
from collections.abc import Sequence

from jml_mcp.core.entities.approval import ApprovalCheck
from jml_mcp.core.entities.execution import PlanHistory, StepState
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.entities.policy import PolicyMode, PolicySettings, ViolationCode
from jml_mcp.core.entities.subject import Question
from jml_mcp.core.entities.ticket import FormField, TicketFields
from jml_mcp.core.logic.plan_progress import is_settled
from jml_mcp.core.logic.ticket_text import one_line
from jml_mcp.core.logic.timing_rules import company_time_text

_VALUE_LIMIT = 200
_OTHER_TOPIC = (
    "This ticket does not seem to be about a person who joins or leaves, so there is no plan for "
    "it. If it is, please set the request type and say who joins or leaves. If not, please move "
    "it to the right team."
)
_S = StepStatus
_STATUS = {
    _S.PENDING: "open",
    _S.RUNNING: "running",
    _S.DONE: "done",
    _S.SIMULATED: "simulated",
    _S.FAILED: "failed, can be tried again",
    _S.BLOCKED: "blocked, a person has to check it",
    _S.ROLLED_BACK: "rolled back",
}


def marker(kind: str, *parts: object) -> str:
    """Names the content of a note, so that posting the same one again can be noticed."""
    content = json.dumps(parts, sort_keys=True, default=str)
    return f"{kind}-{hashlib.sha256(content.encode('utf-8')).hexdigest()[:32]}"


def render_questions(
    questions: Sequence[Question],
    contradicts: Sequence[FormField],
    fields: TicketFields,
    other_topic: bool,
) -> str:
    """What the requester has to settle. It quotes the form, and never the text of the ticket."""
    if other_topic:
        return _OTHER_TOPIC
    lines = ["Before this request can be planned, please settle this on the ticket:", ""]
    lines += [f"- {question.text}" for question in questions]
    for field in contradicts:
        value = one_line(str(getattr(fields, field.value)), _VALUE_LIMIT)
        label = field.value.replace("_", " ")
        lines.append(
            f"- The form says {label} ({value}), but the text of the ticket seems to say something "
            "else. Which one is right? Please correct the other one."
        )
    return "\n".join(lines)


def _step_line(number: int, step: StepState, mode: PolicyMode, settings: PolicySettings) -> str:
    status = _STATUS[step.status]
    if step.status is _S.SIMULATED and mode is PolicyMode.LIVE:
        status = "open, only simulated so far"
    elif step.status is _S.PENDING and step.not_before is not None:
        status += f", not before {company_time_text(step.not_before, settings.time_zone)}"
    return f"{number}. {step.kind}: {status}"


def render_result(history: PlanHistory, check: ApprovalCheck, settings: PolicySettings) -> str:
    """Where a plan stands, from the record of the server. The plan shows the details."""
    lines = [f"Result so far for plan {history.plan_id}"]
    if history.mode is PolicyMode.DRY_RUN:
        lines.append("DRY RUN: nothing was changed. The steps were only simulated.")
    lines.append("")
    lines += [
        _step_line(number, step, history.mode, settings)
        for number, step in enumerate(history.steps, start=1)
    ]
    lines.append("")
    if is_settled(history):
        simulated = history.mode is PolicyMode.DRY_RUN
        lines.append("All steps are simulated." if simulated else "All steps are done.")
    elif not check.approved:
        lines.append("The open steps do not run:")
        lines += [f"- {reason.code}: {reason.message}" for reason in check.reasons]
        missing = {reason.code for reason in check.reasons} == {ViolationCode.NOT_APPROVED}
        lines.append(
            "To go on, somebody has to approve the newest plan on this ticket."
            if missing
            else f"To go on, somebody has to move the ticket out of {settings.approved_status}. "
            "After that, the plan that is newest then needs an approval."
        )
    return "\n".join(lines)
