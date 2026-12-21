# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""An approved leaver plan still waits: nobody is locked out early, no mailbox is lost early."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from jml_mcp.core.entities.plan import Plan, StepKind
from jml_mcp.core.entities.policy import PolicyDecision, PolicySettings, ViolationCode
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.policy import PolicyEngine

from ..factories import REQUESTER, ApprovalFactory, EngineFactory, PlanFactory, StepFactory

K = StepKind
LAST_DAY = date(2027, 1, 31)
SUMMER_DAY = date(2027, 7, 30)
# The settings fixture says 18:00 in Europe/Berlin and 30 days. The same moments in UTC, by hand:
CUTOFF = datetime(2027, 1, 31, 17, 0, tzinfo=UTC)  # winter, one hour ahead of UTC
SUMMER_CUTOFF = datetime(2027, 7, 30, 16, 0, tzinfo=UTC)  # summer, two hours ahead
HOLD_OVER = datetime(2027, 3, 1, 23, 0, tzinfo=UTC)  # 2 March, 00:00 in Berlin
SECOND = timedelta(seconds=1)
DAY = timedelta(days=1)
PARAMS = {
    K.REMOVE_GROUP: {"group": "Sales"},
    K.REMOVE_LICENSE: {"sku": "SKU-SALES"},
    K.CREATE_SUBTASK: {"topic": "mailbox_handover"},
}


def _leaver(
    make_plan: PlanFactory, make_step: StepFactory, kind: StepKind, last_day: date = LAST_DAY
) -> Plan:
    target = {"target": "JML-1"} if kind is K.CREATE_SUBTASK else {}
    step = make_step("s1", kind, params=PARAMS.get(kind, {}), **target)
    return make_plan(steps=(step,), type=RequestType.LEAVER, end_date=last_day)


def _check(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory, now: datetime
) -> PolicyDecision:
    return engine.check_execute(plan, "s1", make_approval(plan), REQUESTER, now)


@pytest.mark.parametrize(
    ("kind", "last_day", "first_moment", "shown"),
    [
        (K.DISABLE_USER, LAST_DAY, CUTOFF, "2027-01-31 18:00"),
        (K.REVOKE_SESSIONS, LAST_DAY, CUTOFF, "2027-01-31 18:00"),
        (K.REMOVE_GROUP, LAST_DAY, CUTOFF, "2027-01-31 18:00"),
        (K.DISABLE_USER, SUMMER_DAY, SUMMER_CUTOFF, "2027-07-30 18:00"),
        (K.REMOVE_LICENSE, LAST_DAY, HOLD_OVER, "2027-03-02 00:00"),
    ],
)
def test_access_is_taken_away_at_its_time_and_not_one_second_earlier(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    kind: StepKind,
    last_day: date,
    first_moment: datetime,
    shown: str,
) -> None:
    plan = _leaver(make_plan, make_step, kind, last_day)
    early = _check(engine, plan, make_approval, first_moment - SECOND)
    assert [(v.code, v.step_id) for v in early.violations] == [(ViolationCode.TOO_EARLY, "s1")]
    assert f"{shown} (Europe/Berlin)" in early.violations[0].message
    for now in (first_moment, first_moment + 400 * DAY):
        assert _check(engine, plan, make_approval, now).allowed


def test_nobody_is_locked_out_on_the_morning_of_the_last_day(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = _leaver(make_plan, make_step, K.DISABLE_USER)
    for hour in (0, 7, 12):
        now = datetime(2027, 1, 31, hour, tzinfo=UTC)
        codes = {v.code for v in _check(engine, plan, make_approval, now).violations}
        assert codes == {ViolationCode.TOO_EARLY}


def test_the_zone_of_the_server_clock_does_not_matter(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = _leaver(make_plan, make_step, K.DISABLE_USER)
    for zone in ("Asia/Tokyo", "America/New_York", "Europe/Berlin"):
        now = CUTOFF.astimezone(ZoneInfo(zone))
        assert _check(engine, plan, make_approval, now).allowed
        assert not _check(engine, plan, make_approval, now - SECOND).allowed


def test_a_time_without_a_zone_is_a_bug_and_never_a_decision(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    with pytest.raises(ValueError, match="time zone"):
        _check(engine, plan, make_approval, datetime(2027, 6, 1, 12))


def test_a_sub_task_does_not_wait_so_the_manager_can_prepare(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    plan = _leaver(make_plan, make_step, K.CREATE_SUBTASK)
    assert _check(engine, plan, make_approval, CUTOFF - 60 * DAY).allowed


def test_a_joiner_plan_runs_before_the_start_date(
    engine: PolicyEngine, plan: Plan, make_approval: ApprovalFactory
) -> None:
    """ADR-011: the account is prepared days ahead and stays disabled."""
    assert plan.start_date is not None
    now = datetime.combine(plan.start_date, time(9), UTC) - 10 * DAY
    assert _check(engine, plan, make_approval, now).allowed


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
    """Without a hold the licence still waits for the cutoff: it goes with the access."""
    engine = engine_factory(settings.model_copy(update={"hold_period_days": 0}))
    plan = _leaver(make_plan, make_step, K.REMOVE_LICENSE)
    assert not _check(engine, plan, make_approval, CUTOFF - SECOND).allowed
    assert _check(engine, plan, make_approval, CUTOFF).allowed


def test_the_cutoff_and_the_zone_come_from_the_settings(
    engine_factory: EngineFactory,
    settings: PolicySettings,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    other = {"leaver_cutoff": time(12, 30), "time_zone": ZoneInfo("America/New_York")}
    engine = engine_factory(settings.model_copy(update=other))
    plan = _leaver(make_plan, make_step, K.DISABLE_USER)
    first_moment = datetime(2027, 1, 31, 17, 30, tzinfo=UTC)
    assert not _check(engine, plan, make_approval, first_moment - SECOND).allowed
    assert _check(engine, plan, make_approval, first_moment).allowed


def test_moving_the_last_day_after_the_approval_breaks_the_hash(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
) -> None:
    approved = _leaver(make_plan, make_step, K.DISABLE_USER)
    moved = approved.model_copy(update={"end_date": LAST_DAY - 20 * DAY})
    decision = engine.check_execute(
        moved, "s1", make_approval(approved), REQUESTER, CUTOFF - 20 * DAY
    )
    assert {v.code for v in decision.violations} == {ViolationCode.HASH_MISMATCH}


@pytest.mark.parametrize("kind", [K.DISABLE_USER, K.REMOVE_LICENSE])
def test_the_last_possible_date_is_no_crash(
    engine: PolicyEngine,
    make_plan: PlanFactory,
    make_step: StepFactory,
    make_approval: ApprovalFactory,
    kind: StepKind,
) -> None:
    """The date comes from a form, so 9999-12-31 plus a hold period must not blow up."""
    plan = _leaver(make_plan, make_step, kind, date.max)
    decision = _check(engine, plan, make_approval, CUTOFF)
    assert {v.code for v in decision.violations} == {ViolationCode.TOO_EARLY}
