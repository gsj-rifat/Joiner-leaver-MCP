# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Every step carries exactly the params its kind needs, and each value is on an allowlist."""

import pytest

from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.entities.policy import PolicyDecision, ViolationCode
from jml_mcp.core.interfaces.policy import PolicyEngine

from ..factories import REQUESTER, TODAY, ApprovalFactory, PlanFactory, StepFactory, plan_type_for

Code = ViolationCode


def codes(decision: PolicyDecision) -> set[ViolationCode]:
    return {violation.code for violation in decision.violations}


def run(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    kind: StepKind,
    params: dict[str, str],
    role: str | None = "sales",
) -> PolicyDecision:
    step = make_step("s1", kind, params=params)
    plan = make_plan(steps=(step,), type=plan_type_for(kind), role=role)
    decision = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY)
    assert {v.code for v in engine.validate_plan(plan)} == codes(decision)
    return decision


@pytest.mark.parametrize(
    ("kind", "params"),
    [
        (StepKind.CREATE_USER, {}),
        (StepKind.CREATE_USER, {"group": "Sales"}),
        (StepKind.CREATE_USER, {"display_name": "Max Muster", "group": "Sales"}),
        (StepKind.DISABLE_USER, {"anything": "x"}),
        (StepKind.REVOKE_SESSIONS, {"anything": "x"}),
        (StepKind.ADD_GROUP, {}),
        (StepKind.ADD_GROUP, {"group": "Sales", "extra": "x"}),
        (StepKind.ADD_GROUP, {"sku": "SKU-SALES"}),
        (StepKind.REMOVE_GROUP, {}),
        (StepKind.ASSIGN_LICENSE, {}),
        (StepKind.ASSIGN_LICENSE, {"sku": "SKU-SALES", "group": "Sales"}),
        (StepKind.REMOVE_LICENSE, {"group": "Sales"}),
        (StepKind.SET_USAGE_LOCATION, {}),
        (StepKind.SET_USAGE_LOCATION, {"usage_location": "DE"}),
        (StepKind.CREATE_SUBTASK, {}),
        (StepKind.CREATE_SUBTASK, {"topic": "hardware", "assignee": "x"}),
    ],
)
def test_params_that_do_not_fit_the_kind_are_invalid(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    kind: StepKind,
    params: dict[str, str],
) -> None:
    decision = run(engine, make_plan, make_step, make_approval, kind, params)
    assert codes(decision) == {Code.INVALID_PARAMS}
    assert decision.violations[0].step_id == "s1"


def test_a_step_without_params_is_fine_where_none_are_needed(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    for kind in (StepKind.DISABLE_USER, StepKind.REVOKE_SESSIONS):
        assert run(engine, make_plan, make_step, make_approval, kind, {}, role=None).allowed


@pytest.mark.parametrize("name", ["Max Muster", "Jan-Luca Schröder", "André Dubois", "x" * 200])
def test_a_clean_display_name_is_allowed(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    name: str,
) -> None:
    params = {"display_name": name}
    kind = StepKind.CREATE_USER
    assert run(engine, make_plan, make_step, make_approval, kind, params, role=None).allowed


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        " Max Muster",
        "Max  Muster",
        "Max\nMuster",
        "Max\u00a0Muster",
        "Max\u200bMuster",  # zero width space
        "Max \u202eretsuM",  # reads right to left, so the approver sees another name
        "x" * 201,
    ],
)
def test_a_display_name_an_approver_cannot_read_as_it_is_gets_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    name: str,
) -> None:
    params = {"display_name": name}
    decision = run(engine, make_plan, make_step, make_approval, StepKind.CREATE_USER, params)
    assert codes(decision) == {Code.INVALID_PARAMS}


@pytest.mark.parametrize("location", ["FR", "de", "DE ", "", "Germany"])
def test_a_usage_location_outside_the_company_value_is_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    location: str,
) -> None:
    params = {"location": location}
    decision = run(engine, make_plan, make_step, make_approval, StepKind.SET_USAGE_LOCATION, params)
    assert codes(decision) == {Code.LOCATION_NOT_ALLOWED}


def test_the_company_usage_location_is_allowed(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    params = {"location": "DE"}
    kind = StepKind.SET_USAGE_LOCATION
    assert run(engine, make_plan, make_step, make_approval, kind, params, role=None).allowed


@pytest.mark.parametrize("topic", ["buy_a_car", "Hardware", "hardware ", ""])
def test_a_sub_task_topic_outside_the_known_ones_is_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    topic: str,
) -> None:
    decision = run(
        engine, make_plan, make_step, make_approval, StepKind.CREATE_SUBTASK, {"topic": topic}
    )
    assert codes(decision) == {Code.TOPIC_NOT_ALLOWED}


def test_a_licence_the_role_grants_is_allowed(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    params = {"sku": "SKU-SALES"}
    assert run(engine, make_plan, make_step, make_approval, StepKind.ASSIGN_LICENSE, params).allowed


@pytest.mark.parametrize("sku", ["SKU-ACCOUNTING", "ANYTHING", "sku-sales", "SKU-SALES ", ""])
def test_assigning_a_licence_the_role_does_not_grant_is_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    sku: str,
) -> None:
    decision = run(
        engine, make_plan, make_step, make_approval, StepKind.ASSIGN_LICENSE, {"sku": sku}
    )
    assert codes(decision) == {Code.LICENSE_NOT_ALLOWED}


@pytest.mark.parametrize("role", [None, "ghost"])
def test_assigning_a_licence_needs_a_known_role(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    role: str | None,
) -> None:
    params = {"sku": "SKU-SALES"}
    decision = run(
        engine, make_plan, make_step, make_approval, StepKind.ASSIGN_LICENSE, params, role
    )
    assert codes(decision) == {Code.ROLE_UNKNOWN}


@pytest.mark.parametrize("role", [None, "accounting"])
def test_removing_any_licence_the_roles_grant_needs_no_matching_role(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    role: str | None,
) -> None:
    params = {"sku": "SKU-SALES"}
    kind = StepKind.REMOVE_LICENSE
    assert run(engine, make_plan, make_step, make_approval, kind, params, role).allowed


def test_removing_a_licence_nobody_is_granted_is_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    params = {"sku": "ENTERPRISE_E5"}
    decision = run(engine, make_plan, make_step, make_approval, StepKind.REMOVE_LICENSE, params)
    assert codes(decision) == {Code.LICENSE_NOT_ALLOWED}
