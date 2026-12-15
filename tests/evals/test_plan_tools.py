"""The real plan tools on every eval ticket. The gold plans are derived without this code."""

from datetime import UTC, datetime

import pytest
from fastmcp.exceptions import ToolError

from evals.build_dataset import DATA, default_context
from evals.schema import EvalCase
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.tools.plan import Planning, plan_joiner, plan_leaver

CASES = [
    EvalCase.model_validate_json(line)
    for line in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
]
CONTEXT = default_context()
TOOLS = {RequestType.JOINER: plan_joiner, RequestType.LEAVER: plan_leaver}


def _planning(case: EvalCase) -> Planning:
    matrix, policy = CONTEXT.matrix, CONTEXT.policy
    settings = build_policy_settings(matrix, policy)
    accounts = build_accounts(CONTEXT.people.values(), matrix, policy.usage_location)
    ticket = Ticket(
        issue_key=case.ticket.issue_key,
        summary=case.ticket.summary,
        description=case.ticket.description,
        status="Open",
        reporter_id=case.ticket.requester_id,
        created=datetime(2026, 12, 10, tzinfo=UTC),
        fields=case.ticket.fields,
    )
    return Planning(
        tickets=InMemoryTicketProvider([ticket]),
        directory=InMemoryDirectory(
            accounts, policy.upn_domain, matrix.group_allowlist, settings.licenses
        ),
        plans=InMemoryPlanStore(),
        engine=PythonPolicyEngine(settings),
        matrix=matrix,
        policy=policy,
        settings=settings,
    )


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
