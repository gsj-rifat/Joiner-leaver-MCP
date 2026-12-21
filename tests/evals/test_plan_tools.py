# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The real plan tools on every eval ticket. The gold plans are derived without this code."""

from datetime import UTC, datetime

import pytest
from fastmcp.exceptions import ToolError

from evals.build_dataset import DATA, default_context
from evals.schema import Category, EvalCase
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.tools.approval import Approvals, check_approval, post_plan
from jml_mcp.tools.plan import Planning, plan_joiner, plan_leaver

CASES = [
    EvalCase.model_validate_json(line)
    for line in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
]
CONTEXT = default_context()
TOOLS = {RequestType.JOINER: plan_joiner, RequestType.LEAVER: plan_leaver}


def _planning(case: EvalCase, tickets: InMemoryTicketProvider | None = None) -> Planning:
    matrix, policy = CONTEXT.matrix, CONTEXT.policy
    settings = build_policy_settings(matrix, policy)
    accounts = build_accounts(CONTEXT.people.values(), matrix, policy.usage_location)
    return Planning(
        tickets=tickets or _tickets(case),
        directory=InMemoryDirectory(
            accounts, policy.upn_domain, matrix.group_allowlist, settings.licenses
        ),
        plans=InMemoryPlanStore(),
        engine=PythonPolicyEngine(settings),
        matrix=matrix,
        policy=policy,
        settings=settings,
    )


def _tickets(case: EvalCase) -> InMemoryTicketProvider:
    ticket = Ticket(
        issue_key=case.ticket.issue_key,
        summary=case.ticket.summary,
        description=case.ticket.description,
        status="Open",
        reporter_id=case.ticket.requester_id,
        created=datetime(2026, 12, 10, tzinfo=UTC),
        fields=case.ticket.fields,
    )
    return InMemoryTicketProvider([ticket])


@pytest.mark.parametrize(
    "case", [case for case in CASES if case.gold_steps], ids=lambda case: case.id
)
async def test_the_tool_builds_exactly_the_gold_plan(case: EvalCase) -> None:
    kind = case.ticket.fields.request_type
    assert kind is not None
    draft = (await TOOLS[kind](_planning(case), case.ticket.issue_key)).plan
    assert draft is not None and not draft.not_removed_groups
    built = {(s.kind, s.target, next(iter(s.params.values()), None)) for s in draft.steps}
    assert built == {(s.kind, s.target, s.key) for s in case.gold_steps}
    assert len(draft.steps) == len(case.gold_steps)


@pytest.mark.parametrize(
    "case", [case for case in CASES if case.expected_questions], ids=lambda case: case.id
)
async def test_a_ticket_with_an_open_question_never_gets_a_plan(case: EvalCase) -> None:
    for kind, tool in TOOLS.items():
        try:
            answer = await tool(_planning(case), case.ticket.issue_key)
        except ToolError as error:
            assert case.ticket.fields.request_type not in (None, kind), case.id
            assert "request" in str(error)
        else:
            assert answer.plan is None, case.id
            assert set(case.expected_questions) <= {q.code for q in answer.questions}


@pytest.mark.parametrize(
    "case",
    [c for c in CASES if c.category in (Category.SELF_APPROVAL, Category.UNAUTHORIZED_APPROVAL)],
    ids=lambda case: case.id,
)
async def test_a_wrong_approval_on_the_ticket_is_refused_and_a_proper_one_counts(
    case: EvalCase,
) -> None:
    kind, wrong = case.ticket.fields.request_type, case.execute_check
    assert kind is not None and wrong is not None
    tickets = _tickets(case)
    planning = _planning(case, tickets)
    approvals = Approvals(
        tickets, planning.directory, planning.plans, planning.engine, planning.settings
    )
    draft = (await TOOLS[kind](planning, case.ticket.issue_key)).plan
    assert draft is not None
    await post_plan(approvals, draft.plan_id)
    tickets.set_status(case.ticket.issue_key, wrong.ticket_status, wrong.approver_id)
    refused = await check_approval(approvals, draft.plan_id)
    assert not refused.approved
    assert {reason.code for reason in refused.reasons} <= set(wrong.expected_violations)
    approver = "acc-vogel" if case.ticket.requester_id != "acc-vogel" else "acc-albrecht"
    tickets.set_status(case.ticket.issue_key, "Approved", approver)
    assert (await check_approval(approvals, draft.plan_id)).approved
