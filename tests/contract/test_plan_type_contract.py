# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A plan holds only the kinds of its type: a joiner plan cannot disable, a leaver cannot grant."""

import pytest

from jml_mcp.core.entities.plan import Plan, StepKind
from jml_mcp.core.entities.policy import ViolationCode
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.policy import PolicyEngine

from ..factories import REQUESTER, TODAY, ApprovalFactory, PlanFactory, StepFactory

K = StepKind
WRONG = ViolationCode.KIND_NOT_IN_PLAN_TYPE

# Valid params and role for each kind, so the plan type is the only thing wrong.
LEAVER_ONLY = [
    (K.DISABLE_USER, {}, None),
    (K.REVOKE_SESSIONS, {}, None),
    (K.REMOVE_GROUP, {"group": "Sales"}, None),
    (K.REMOVE_LICENSE, {"sku": "SKU-SALES"}, None),
]
JOINER_ONLY = [
    (K.CREATE_USER, {"display_name": "Max Muster"}, None),
    (K.SET_USAGE_LOCATION, {"location": "DE"}, None),
    (K.ADD_GROUP, {"group": "Sales"}, "sales"),
    (K.ASSIGN_LICENSE, {"sku": "SKU-SALES"}, "sales"),
]


def one_step_plan(
    make_plan: PlanFactory,
    make_step: StepFactory,
    plan_type: RequestType,
    kind: StepKind,
    params: dict[str, str],
    role: str | None,
) -> Plan:
    step = make_step("s1", kind, params=params)
    return make_plan(steps=(step,), type=plan_type, role=role)


@pytest.mark.parametrize(
    ("plan_type", "kind", "params", "role"),
    [(RequestType.JOINER, *case) for case in LEAVER_ONLY]
    + [(RequestType.LEAVER, *case) for case in JOINER_ONLY],
)
def test_a_kind_outside_the_plan_type_is_rejected_even_when_approved(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    plan_type: RequestType,
    kind: StepKind,
    params: dict[str, str],
    role: str | None,
) -> None:
    plan = one_step_plan(make_plan, make_step, plan_type, kind, params, role)
    found = engine.validate_plan(plan)
    assert [(v.code, v.step_id) for v in found] == [(WRONG, "s1")]
    decision = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY)
    assert [(v.code, v.step_id) for v in decision.violations] == [(WRONG, "s1")]


@pytest.mark.parametrize(
    ("plan_type", "kind", "params", "role"),
    [(RequestType.LEAVER, *case) for case in LEAVER_ONLY]
    + [(RequestType.JOINER, *case) for case in JOINER_ONLY],
)
def test_a_kind_inside_the_plan_type_is_allowed(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    plan_type: RequestType,
    kind: StepKind,
    params: dict[str, str],
    role: str | None,
) -> None:
    plan = one_step_plan(make_plan, make_step, plan_type, kind, params, role)
    assert engine.validate_plan(plan) == ()
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, TODAY).allowed


@pytest.mark.parametrize("plan_type", list(RequestType))
def test_a_subtask_fits_both_plan_types(
    engine: PolicyEngine, make_plan: PlanFactory, make_step: StepFactory, plan_type: RequestType
) -> None:
    subtask = make_step("s1", K.CREATE_SUBTASK, target="JML-1", params={"topic": "hardware"})
    assert engine.validate_plan(make_plan(steps=(subtask,), type=plan_type)) == ()


def test_every_wrong_step_is_reported(
    engine: PolicyEngine, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    steps = (
        make_step("s1", K.CREATE_USER),
        make_step("s2", K.DISABLE_USER),
        make_step("s3", K.REVOKE_SESSIONS),
    )
    found = engine.validate_plan(make_plan(steps=steps, type=RequestType.JOINER))
    assert [(v.code, v.step_id) for v in found] == [(WRONG, "s2"), (WRONG, "s3")]
