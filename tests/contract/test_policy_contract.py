# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every PolicyEngine implementation must show. See docs/THREAT_MODEL.md."""

import pytest

from jml_mcp.core.entities.plan import Plan, StepKind, StepStatus
from jml_mcp.core.entities.policy import (
    PolicyDecision,
    PolicyMode,
    PolicySettings,
    ViolationCode,
)
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.policy import PolicyEngine

from ..factories import (
    APPROVER,
    REQUESTER,
    TODAY,
    ApprovalFactory,
    EngineFactory,
    PlanFactory,
    StepFactory,
    plan_type_for,
)

Code = ViolationCode


def codes(decision: PolicyDecision) -> set[ViolationCode]:
    return {violation.code for violation in decision.violations}


def test_approved_step_is_allowed(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    decision = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY)
    assert decision.allowed
    assert decision.violations == ()


def test_dry_run_is_the_default_mode(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    assert (
        engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY).mode
        is PolicyMode.DRY_RUN
    )


def test_live_mode_needs_explicit_settings(
    engine_factory: EngineFactory,
    settings: PolicySettings,
    plan: Plan,
    make_approval: ApprovalFactory,
) -> None:
    live = engine_factory(settings.model_copy(update={"dry_run": False}))
    assert (
        live.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY).mode
        is PolicyMode.LIVE
    )


def test_dry_run_still_enforces_every_rule(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    approval = make_approval(plan, ticket_status="In review")
    decision = engine.check_execute(plan, "s1", approval, REQUESTER, TODAY)
    assert decision.mode is PolicyMode.DRY_RUN
    assert not decision.allowed


@pytest.mark.parametrize(
    ("override", "expected"),
    [
        ({"ticket_status": "In review"}, Code.NOT_APPROVED),
        ({"ticket_status": "approved"}, Code.NOT_APPROVED),
        ({"approver_id": "acc-stranger"}, Code.APPROVER_NOT_ALLOWED),
        ({"approver_id": " acc-approver"}, Code.APPROVER_NOT_ALLOWED),
        ({"approved_hash": "0" * 64}, Code.HASH_MISMATCH),
        ({"approved_plan_id": "plan-2"}, Code.PLAN_MISMATCH),
        ({"approved_plan_id": "PLAN-1"}, Code.PLAN_MISMATCH),
        ({"form_hash": "form-2"}, Code.FORM_CHANGED),
        ({"form_hash": ""}, Code.FORM_CHANGED),
    ],
)
def test_approval_record_violations(
    engine: PolicyEngine,
    plan: Plan,
    make_approval: ApprovalFactory,
    override: dict[str, str],
    expected: ViolationCode,
) -> None:
    decision = engine.check_execute(plan, "s1", make_approval(plan, **override), REQUESTER, TODAY)
    assert codes(decision) == {expected}


@pytest.mark.parametrize("requester", [APPROVER, "ACC-Approver", "  acc-approver\t"])
def test_self_approval_is_caught_despite_case_and_whitespace(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory, requester: str
) -> None:
    decision = engine.check_execute(plan, "s1", make_approval(plan), requester, TODAY)
    assert codes(decision) == {Code.SELF_APPROVAL}


def test_unknown_step_is_rejected(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    decision = engine.check_execute(plan, "nope", make_approval(plan), REQUESTER, TODAY)
    assert codes(decision) == {Code.UNKNOWN_STEP}


def test_plan_edited_after_approval_changes_the_hash(
    engine: PolicyEngine,
    plan: Plan,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    approval = make_approval(plan)
    retargeted = make_plan(
        steps=(make_step("s1", target="other.person@test.example.com"),), role=plan.role
    )
    extended = make_plan(
        steps=(*plan.steps, make_step("s3", StepKind.ASSIGN_LICENSE)), role=plan.role
    )
    for edited in (retargeted, extended):
        assert codes(engine.check_execute(edited, "s1", approval, REQUESTER, TODAY)) == {
            Code.HASH_MISMATCH
        }


def test_execution_progress_does_not_invalidate_approval(
    engine: PolicyEngine, plan: Plan, make_plan: PlanFactory, make_approval: ApprovalFactory
) -> None:
    approval = make_approval(plan)
    s1_done = plan.steps[0].model_copy(update={"status": StepStatus.DONE})
    progressed = make_plan(steps=(s1_done, plan.steps[1]), role=plan.role)
    assert engine.check_execute(progressed, "s2", approval, REQUESTER, TODAY).allowed


@pytest.mark.parametrize(
    "status", [s for s in StepStatus if s not in (StepStatus.DONE, StepStatus.SIMULATED)]
)
def test_unfinished_dependency_blocks_the_step(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    status: StepStatus,
) -> None:
    first = make_step("s1", status=status)
    second = make_step("s2", StepKind.ADD_GROUP, params={"group": "Sales"}, depends_on=("s1",))
    blocked_plan = make_plan(steps=(first, second), role="sales")
    decision = engine.check_execute(
        blocked_plan, "s2", make_approval(blocked_plan), REQUESTER, TODAY
    )
    assert codes(decision) == {Code.DEPENDENCY_NOT_DONE}


@pytest.mark.parametrize(
    ("dry_run", "expected"), [(True, set()), (False, {Code.DEPENDENCY_NOT_DONE})]
)
def test_a_simulated_dependency_counts_in_dry_run_only(
    engine_factory: EngineFactory,
    settings: PolicySettings,
    plan: Plan,
    make_plan: PlanFactory,
    make_approval: ApprovalFactory,
    dry_run: bool,
    expected: set[Code],
) -> None:
    """A preview must never pass for real work once the server writes."""
    engine = engine_factory(settings.model_copy(update={"dry_run": dry_run}))
    simulated = plan.steps[0].model_copy(update={"status": StepStatus.SIMULATED})
    previewed = make_plan(steps=(simulated, plan.steps[1]), role=plan.role)
    decision = engine.check_execute(previewed, "s2", make_approval(plan), REQUESTER, TODAY)
    assert codes(decision) == expected


@pytest.mark.parametrize(
    "group",
    ["Global Administrators", "Privileged Role Administrator", "sales", "Sales ", ""],
)
@pytest.mark.parametrize("kind", [StepKind.ADD_GROUP, StepKind.REMOVE_GROUP])
def test_groups_outside_the_allowlist_are_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    group: str,
    kind: StepKind,
) -> None:
    step = make_step("s1", kind, params={"group": group})
    risky = make_plan(steps=(step,), type=plan_type_for(kind), role="sales")
    decision = engine.check_execute(risky, "s1", make_approval(risky), REQUESTER, TODAY)
    assert codes(decision) == {Code.GROUP_NOT_ALLOWED}
    assert decision.violations[0].step_id == "s1"


def test_group_step_without_a_group_has_invalid_params(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    bare = make_plan(steps=(make_step("s1", StepKind.ADD_GROUP),), role="sales")
    decision = engine.check_execute(bare, "s1", make_approval(bare), REQUESTER, TODAY)
    assert codes(decision) == {Code.INVALID_PARAMS}


@pytest.mark.parametrize(
    "target",
    ["a@evil.com", "a@test.example.com.evil.com", "not-an-upn", " a@test.example.com"],
)
def test_targets_outside_the_test_domain_are_rejected(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    target: str,
) -> None:
    step = make_step("s1", StepKind.DISABLE_USER, target=target)
    foreign = make_plan(steps=(step,), type=RequestType.LEAVER)
    decision = engine.check_execute(foreign, "s1", make_approval(foreign), REQUESTER, TODAY)
    assert codes(decision) == {Code.INVALID_UPN}


def test_subtask_target_is_an_issue_key_not_a_upn(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    subtask = make_plan(
        steps=(
            make_step("s1", StepKind.CREATE_SUBTASK, target="JML-1", params={"topic": "hardware"}),
        )
    )
    assert engine.check_execute(subtask, "s1", make_approval(subtask), REQUESTER, TODAY).allowed


def test_every_violation_is_reported(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    approval = make_approval(
        plan, ticket_status="In review", approver_id="acc-stranger", approved_hash="0" * 64
    )
    decision = engine.check_execute(plan, "s1", approval, REQUESTER, TODAY)
    assert codes(decision) == {Code.NOT_APPROVED, Code.APPROVER_NOT_ALLOWED, Code.HASH_MISMATCH}


def test_valid_plan_has_no_violations(engine: PolicyEngine, plan: Plan) -> None:
    assert engine.validate_plan(plan) == ()


def test_validate_plan_reports_bad_groups_and_targets(
    engine: PolicyEngine, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    bad = make_plan(
        steps=(
            make_step("s1", StepKind.CREATE_USER, target="a@evil.com"),
            make_step("s2", StepKind.ADD_GROUP, params={"group": "Global Administrators"}),
        ),
        role="sales",
    )
    found = {(v.code, v.step_id) for v in engine.validate_plan(bad)}
    assert found == {(Code.INVALID_UPN, "s1"), (Code.GROUP_NOT_ALLOWED, "s2")}
