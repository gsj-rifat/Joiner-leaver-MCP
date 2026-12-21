# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The role scope: a person only gets what their role grants, not what any role grants."""

import pytest

from jml_mcp.core.entities.plan import Step, StepKind
from jml_mcp.core.entities.policy import PolicyDecision, ViolationCode
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.policy import PolicyEngine

from ..factories import REQUESTER, TODAY, ApprovalFactory, PlanFactory, StepFactory

Code = ViolationCode


def codes(decision: PolicyDecision) -> set[ViolationCode]:
    return {violation.code for violation in decision.violations}


def add_group(make_step: StepFactory, group: str) -> Step:
    return make_step("s1", StepKind.ADD_GROUP, params={"group": group})


def test_a_group_that_only_another_role_grants_is_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = make_plan(steps=(add_group(make_step, "Accounting"),), role="sales")
    decision = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY)
    assert codes(decision) == {Code.GROUP_NOT_IN_ROLE}
    assert decision.violations[0].step_id == "s1"
    assert {v.code for v in engine.validate_plan(plan)} == {Code.GROUP_NOT_IN_ROLE}


def test_a_group_the_role_grants_is_allowed(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = make_plan(steps=(add_group(make_step, "Accounting"),), role="accounting")
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY).allowed


@pytest.mark.parametrize("role", [None, "ghost", "Sales", "sales "])
def test_adding_a_group_needs_a_known_role_matched_exactly(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    role: str | None,
) -> None:
    plan = make_plan(steps=(add_group(make_step, "Sales"),), role=role)
    decision = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY)
    assert codes(decision) == {Code.ROLE_UNKNOWN}
    assert {v.code for v in engine.validate_plan(plan)} == {Code.ROLE_UNKNOWN}


def test_steps_without_a_group_need_no_role(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = make_plan(steps=(make_step("s1", StepKind.DISABLE_USER),), type=RequestType.LEAVER)
    assert plan.role is None
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY).allowed


@pytest.mark.parametrize("role", [None, "sales"])
def test_removing_any_allowlisted_group_needs_no_matching_role(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    role: str | None,
) -> None:
    removal = make_step("s1", StepKind.REMOVE_GROUP, params={"group": "Accounting"})
    plan = make_plan(steps=(removal,), type=RequestType.LEAVER, role=role)
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY).allowed


def test_changing_the_role_after_approval_is_caught(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    step = add_group(make_step, "Accounting")
    approved = make_plan(steps=(step,), role="accounting")
    swapped = make_plan(steps=(step,), role="sales")
    decision = engine.check_execute(swapped, "s1", make_approval(approved), REQUESTER, TODAY)
    assert codes(decision) == {Code.HASH_MISMATCH, Code.GROUP_NOT_IN_ROLE}
