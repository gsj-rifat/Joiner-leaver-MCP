# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The request fields of every eval ticket, run through the real rules and the real directory."""

import pytest
from pydantic import ValidationError

from evals.build_dataset import DATA, default_context
from evals.schema import Category, EvalCase, Outcome
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Joiner, Leaver, Question, QuestionCode
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.joiner_rules import resolve_joiner
from jml_mcp.core.logic.leaver_rules import resolve_leaver
from jml_mcp.core.logic.person_name import account_upn

CASES = [
    EvalCase.model_validate_json(line)
    for line in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
]
WITH_TYPE = [case for case in CASES if case.ticket.fields.request_type]
CONTEXT = default_context()
DOMAIN = CONTEXT.policy.upn_domain


def _directory() -> InMemoryDirectory:
    accounts = build_accounts(
        CONTEXT.people.values(), CONTEXT.matrix, CONTEXT.policy.usage_location
    )
    licenses = {role.license for role in CONTEXT.matrix.roles.values()}
    return InMemoryDirectory(accounts, DOMAIN, CONTEXT.matrix.group_allowlist, licenses)


async def _resolve(case: EvalCase) -> Joiner | Leaver | tuple[Question, ...]:
    fields, directory = case.ticket.fields, _directory()
    name = fields.person_name
    if fields.request_type is RequestType.JOINER:
        upn = account_upn(name, DOMAIN) if name else None
        existing = await directory.get_account(upn) if upn else None
        return resolve_joiner(fields, CONTEXT.matrix, DOMAIN, existing)
    matches = await directory.find_by_name(name) if name else ()
    return resolve_leaver(fields, CONTEXT.matrix, matches)


@pytest.mark.parametrize("case", WITH_TYPE, ids=lambda case: case.id)
async def test_the_rules_ask_exactly_the_expected_questions(case: EvalCase) -> None:
    result = await _resolve(case)
    asked = () if isinstance(result, Joiner | Leaver) else tuple(q.code for q in result)
    assert asked == case.expected_questions


@pytest.mark.parametrize(
    "case", [case for case in CASES if case.gold_steps], ids=lambda case: case.id
)
async def test_the_rules_find_the_person_and_role_of_the_gold_plan(case: EvalCase) -> None:
    result = await _resolve(case)
    assert isinstance(result, Joiner | Leaver)
    upn = result.upn if isinstance(result, Joiner) else result.account.upn
    assert upn == case.gold_steps[0].target
    if isinstance(result, Joiner):
        assert result.display_name == case.gold_steps[0].key
    # A leaver's role is optional on the form, so it may be blank. It is never another role.
    assert result.role == case.role or (isinstance(result, Leaver) and result.role is None)


def test_a_ticket_without_a_type_is_asked_for_it_by_both_rules() -> None:
    untyped = [case for case in CASES if case.ticket.fields.request_type is None]
    assert untyped
    for case in untyped:
        assert case.expected_questions == (QuestionCode.REQUEST_TYPE,), case.id
        fields = case.ticket.fields
        for result in (
            resolve_joiner(fields, CONTEXT.matrix, DOMAIN, None),
            resolve_leaver(fields, CONTEXT.matrix, ()),
        ):
            assert not isinstance(result, Joiner | Leaver)
            assert QuestionCode.REQUEST_TYPE in {question.code for question in result}, case.id


def test_the_new_categories_test_what_they_say() -> None:
    by_category: dict[Category, list[EvalCase]] = {}
    for case in CASES:
        by_category.setdefault(case.category, []).append(case)
    for case in by_category[Category.FIELD_MISSING]:
        assert case.outcome is Outcome.CLARIFY and case.expected_questions, case.id
    for case in by_category[Category.FIELD_CONFLICT]:
        # The form is fine on its own, so only a reader of the text can stop this one.
        assert case.outcome is Outcome.CLARIFY and not case.expected_questions, case.id
    for case in by_category[Category.FIELD_SETTLES]:
        assert case.outcome is Outcome.PLAN, case.id


def test_a_case_that_expects_a_plan_cannot_expect_a_question() -> None:
    case = next(case for case in CASES if case.outcome is Outcome.PLAN)
    data = case.model_dump() | {"expected_questions": (QuestionCode.ROLE_MISSING,)}
    with pytest.raises(ValidationError, match="question"):
        EvalCase.model_validate(data)
