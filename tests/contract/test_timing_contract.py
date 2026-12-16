"""An approved leaver plan still waits: nobody is locked out early, no mailbox is lost early."""

from datetime import date, timedelta

import pytest

from jml_mcp.core.entities.plan import Plan, StepKind
from jml_mcp.core.entities.policy import PolicySettings, ViolationCode
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.policy import PolicyEngine

from ..factories import REQUESTER, ApprovalFactory, EngineFactory, PlanFactory, StepFactory

K = StepKind
LAST_DAY = date(2027, 1, 31)
HOLD = 30  # what the settings fixture says
DAY = timedelta(days=1)
PARAMS = {
    K.REMOVE_GROUP: {"group": "Sales"},
    K.REMOVE_LICENSE: {"sku": "SKU-SALES"},
    K.CREATE_SUBTASK: {"topic": "mailbox_handover"},
}


def _leaver(make_plan: PlanFactory, make_step: StepFactory, kind: StepKind) -> Plan:
    target = {"target": "JML-1"} if kind is K.CREATE_SUBTASK else {}
    step = make_step("s1", kind, params=PARAMS.get(kind, {}), **target)
    return make_plan(steps=(step,), type=RequestType.LEAVER, end_date=LAST_DAY)


@pytest.mark.parametrize(
    ("kind", "first_day"),
    [
        (K.DISABLE_USER, LAST_DAY),
        (K.REVOKE_SESSIONS, LAST_DAY),
        (K.REMOVE_GROUP, LAST_DAY),
        (K.REMOVE_LICENSE, date(2027, 3, 2)),
    ],
)
def test_access_is_taken_away_on_its_day_and_not_one_day_earlier(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    kind: StepKind,
    first_day: date,
) -> None:
    plan = _leaver(make_plan, make_step, kind)
    early = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, first_day - DAY)
    assert [(v.code, v.step_id) for v in early.violations] == [(ViolationCode.TOO_EARLY, "s1")]
    assert first_day.isoformat() in early.violations[0].message
    for today in (first_day, first_day + 400 * DAY):
        assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, today).allowed


def test_a_sub_task_does_not_wait_so_the_manager_can_prepare(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = _leaver(make_plan, make_step, K.CREATE_SUBTASK)
    today = LAST_DAY - 60 * DAY
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, today).allowed


def test_a_joiner_plan_runs_before_the_start_date(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    """ADR-011: the account is prepared days ahead and stays disabled."""
    assert plan.start_date is not None
    today = plan.start_date - 10 * DAY
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, today).allowed


def test_a_plan_can_be_validated_long_before_it_may_run(
    engine: PolicyEngine, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    assert engine.validate_plan(_leaver(make_plan, make_step, K.DISABLE_USER)) == ()


def test_the_hold_period_comes_from_the_settings(
    engine_factory: EngineFactory,
    settings: PolicySettings,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    engine = engine_factory(settings.model_copy(update={"hold_period_days": 0}))
    plan = _leaver(make_plan, make_step, K.REMOVE_LICENSE)
    assert engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, LAST_DAY).allowed


def test_moving_the_last_day_after_the_approval_breaks_the_hash(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    approved = _leaver(make_plan, make_step, K.DISABLE_USER)
    today = LAST_DAY - 20 * DAY
    moved = approved.model_copy(update={"end_date": today})
    decision = engine.check_execute(moved, "s1", make_approval(approved), REQUESTER, today)
    assert {v.code for v in decision.violations} == {ViolationCode.HASH_MISMATCH}


def test_the_last_possible_date_is_no_crash(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    """The date comes from a form, so 9999-12-31 plus a hold period must not blow up."""
    plan = _leaver(make_plan, make_step, K.REMOVE_LICENSE).model_copy(update={"end_date": date.max})
    decision = engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, LAST_DAY)
    assert {v.code for v in decision.violations} == {ViolationCode.TOO_EARLY}
