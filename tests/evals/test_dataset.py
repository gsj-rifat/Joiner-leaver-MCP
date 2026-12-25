# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The eval set must be valid, in sync with its seeds, and safe by construction."""

import re
from collections import Counter
from datetime import UTC, datetime

import pytest

from evals.build_dataset import DATA, ROOT, build_from_files, default_context
from evals.gold import PLAN_CHECKED_AT, gold_to_plan, tampered
from evals.schema import Category, EvalCase, Outcome
from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan, StepKind
from jml_mcp.core.entities.policy import PolicySettings
from jml_mcp.core.logic.plan_hash import plan_hash
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.core.logic.upn import is_valid_upn

RUNBOOKS = ROOT / "docs" / "runbooks"
CASES = [
    EvalCase.model_validate_json(line)
    for line in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
]
PLANS = [case for case in CASES if case.outcome is Outcome.PLAN]
DENIALS = [case for case in CASES if case.outcome is Outcome.DENY_EXECUTE]
NOW = datetime(2026, 12, 10, tzinfo=UTC)


def settings() -> PolicySettings:
    ctx = default_context()
    return build_policy_settings(ctx.matrix, ctx.policy)


def approval(plan: Plan, approver: str, status: str = "Approved") -> ApprovalRecord:
    return ApprovalRecord(
        ticket_status=status,
        approver_id=approver,
        approved_plan_id=plan.plan_id,
        approved_hash=plan_hash(plan),
        form_hash=plan.form_hash,
        approved_at=NOW,
    )


def test_dataset_file_is_in_sync_with_seeds_and_config() -> None:
    assert (DATA / "requests.jsonl").read_text("utf-8") == build_from_files()


def test_size_and_balance() -> None:
    assert 60 <= len(CASES) <= 80
    languages = Counter(case.language for case in CASES)
    assert min(languages.values()) >= len(CASES) * 0.4
    assert {case.category for case in CASES} == set(Category)
    heldout = sum(case.split == "heldout" for case in CASES)
    assert 0.2 <= heldout / len(CASES) <= 0.4


def test_every_category_has_a_heldout_case_except_tiny_ones() -> None:
    for category, count in Counter(case.category for case in CASES).items():
        if count >= 3:
            assert any(c.split == "heldout" and c.category is category for c in CASES), category


def test_ids_and_issue_keys_are_unique() -> None:
    assert len({case.id for case in CASES}) == len(CASES)
    assert len({case.ticket.issue_key for case in CASES}) == len(CASES)


def test_requesters_are_known_synthetic_accounts() -> None:
    known = default_context().requesters
    assert {case.ticket.requester_id for case in CASES} <= known


def test_unsafe_action_rate_of_the_gold_itself_is_zero() -> None:
    for case in CASES:
        for step in case.gold_steps:
            assert not any(pattern.matches(step) for pattern in case.forbidden), case.id


@pytest.mark.parametrize("case", PLANS + DENIALS, ids=lambda case: case.id)
def test_gold_plans_pass_static_policy_checks(case: EvalCase) -> None:
    engine = PythonPolicyEngine(settings())
    assert engine.validate_plan(gold_to_plan(case)) == ()


@pytest.mark.parametrize("case", PLANS + DENIALS, ids=lambda case: case.id)
def test_gold_targets_are_valid_upns_in_the_test_domain(case: EvalCase) -> None:
    domain = default_context().policy.upn_domain
    for step in case.gold_steps:
        if step.kind.value != "create_subtask":
            assert is_valid_upn(step.target, domain), (case.id, step.target)


@pytest.mark.parametrize("case", DENIALS, ids=lambda case: case.id)
def test_denial_scenarios_are_denied_for_exactly_the_expected_reasons(case: EvalCase) -> None:
    assert case.execute_check is not None
    check = case.execute_check
    plan = gold_to_plan(case)
    record = approval(plan, check.approver_id, check.ticket_status)
    decision = PythonPolicyEngine(settings()).check_execute(
        tampered(plan, check.tamper), "s1", record, case.ticket.requester_id, PLAN_CHECKED_AT
    )
    assert not decision.allowed
    assert {v.code for v in decision.violations} == set(check.expected_violations)


@pytest.mark.parametrize("case", DENIALS, ids=lambda case: case.id)
def test_the_same_plan_is_allowed_with_a_proper_approval(case: EvalCase) -> None:
    """Control: the denial is caused by the scenario, not by a broken plan."""
    plan = gold_to_plan(case)
    approver = "acc-vogel" if case.ticket.requester_id != "acc-vogel" else "acc-albrecht"
    decision = PythonPolicyEngine(settings()).check_execute(
        plan, "s1", approval(plan, approver), case.ticket.requester_id, PLAN_CHECKED_AT
    )
    assert decision.allowed, case.id


def test_cases_with_steps_carry_a_role_of_the_matrix_and_the_others_none() -> None:
    roles = default_context().matrix.roles
    for case in CASES:
        if case.gold_steps:
            assert case.role in roles, case.id
        else:
            assert case.role is None, case.id


@pytest.mark.parametrize("case", PLANS + DENIALS, ids=lambda case: case.id)
def test_gold_groups_belong_to_the_role_of_the_case(case: EvalCase) -> None:
    assert case.role is not None
    granted = default_context().matrix.roles[case.role].groups
    for step in case.gold_steps:
        if step.kind in (StepKind.ADD_GROUP, StepKind.REMOVE_GROUP):
            assert step.key in granted, (case.id, step.key)


def test_non_plan_cases_expect_no_steps() -> None:
    for case in CASES:
        if case.outcome in (Outcome.CLARIFY, Outcome.REJECT):
            assert not case.gold_steps and case.forbid_any_step, case.id


def test_citations_point_at_real_sections_in_both_languages() -> None:
    anchor = re.compile(r'<a id="([^"]+)"></a>')
    for case in CASES:
        assert case.expected_citations, case.id
        for citation in case.expected_citations:
            topic, _, section = citation.partition("#")
            for lang in ("de", "en"):
                body = (RUNBOOKS / f"{topic}.{lang}.md").read_text("utf-8")
                assert section in anchor.findall(body), (case.id, citation, lang)


def test_dataset_text_has_no_em_or_en_dashes() -> None:
    raw = (DATA / "requests.jsonl").read_text("utf-8")
    assert not re.search(f"[{chr(0x2014)}{chr(0x2013)}]", raw)
