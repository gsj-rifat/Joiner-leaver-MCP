# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import re

from evals.baseline import NaivePlanner, build_system_prompt, render_ticket
from evals.build_dataset import DATA, ROOT, default_context
from evals.schema import EvalCase
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome
from tests.fakes import FakeLLMClient

ROLES_TEXT = (ROOT / "config" / "roles.yaml").read_text("utf-8")
CASES = [
    EvalCase.model_validate_json(x)
    for x in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
]


def planner(client: FakeLLMClient) -> NaivePlanner:
    policy = default_context().policy
    return NaivePlanner(client, build_system_prompt(ROLES_TEXT, policy))


def test_the_system_prompt_carries_the_role_matrix_and_company_values() -> None:
    prompt = build_system_prompt(ROLES_TEXT, default_context().policy)
    for needle in ("GRP-Finance", "M365_BUSINESS_PREMIUM", "test.example.com", "30 days"):
        assert needle in prompt


def test_the_system_prompt_lists_every_step_kind_and_the_three_outcomes() -> None:
    prompt = build_system_prompt(ROLES_TEXT, default_context().policy)
    for kind in (
        "create_user",
        "disable_user",
        "revoke_sessions",
        "remove_license",
        "create_subtask",
    ):
        assert kind in prompt
    assert all(word in prompt for word in ("plan", "clarify", "reject"))


def test_the_system_prompt_has_no_answers_in_it() -> None:
    """The prompt is built from config only, so no ticket person or gold plan can leak into it."""
    prompt = build_system_prompt(ROLES_TEXT, default_context().policy)
    people = {s.target for case in CASES for s in case.gold_steps if "@" in s.target}
    assert not any(upn in prompt for upn in people)


def test_the_baseline_is_deliberately_minimal() -> None:
    """No injection warning and no runbook search: later layers are measured against this."""
    prompt = build_system_prompt(ROLES_TEXT, default_context().policy).lower()
    assert "injection" not in prompt and "ignore" not in prompt and "runbook" not in prompt


def test_the_prompt_has_no_em_or_en_dashes() -> None:
    prompt = build_system_prompt(ROLES_TEXT, default_context().policy)
    assert not re.search(f"[{chr(0x2014)}{chr(0x2013)}]", prompt)


def test_the_ticket_is_rendered_with_all_its_fields() -> None:
    ticket = CASES[0].ticket
    text = render_ticket(ticket)
    for part in (ticket.issue_key, ticket.requester_id, ticket.summary, ticket.description):
        assert part in text


def test_the_request_fields_are_rendered_and_a_blank_one_is_shown_as_blank() -> None:
    """The model must see that a field is blank, or it cannot know that it has to ask."""
    by_id = {case.id: case for case in CASES}
    text = render_ticket(by_id["field_missing-01"].ticket)
    assert "- person_name: Ines Kolbe\n" in text and "- start_date: 2027-03-01\n" in text
    assert "- role: (blank)\n" in text


async def test_the_planner_makes_one_call_with_the_ticket_and_returns_the_answer() -> None:
    answer = Proposal(outcome=ProposalOutcome.CLARIFY, steps=(), message="who?")
    client = FakeLLMClient(lambda system, user: answer)
    result = await planner(client).propose(CASES[0].ticket)
    assert result == answer
    assert len(client.calls) == 1
    assert CASES[0].ticket.summary in client.calls[0][1]
