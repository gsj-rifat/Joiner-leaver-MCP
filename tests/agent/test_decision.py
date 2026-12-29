# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The next move follows from what the server says now, never from what the agent remembers."""

from datetime import UTC, datetime, timedelta

import pytest

from jml_mcp.agent.decision import Decision, decide
from jml_mcp.core.entities.approval import ApprovalCheck
from jml_mcp.core.entities.execution import PlanHistory, StepState
from jml_mcp.core.entities.plan import StepKind, StepStatus
from jml_mcp.core.entities.policy import PolicyMode, Violation, ViolationCode
from jml_mcp.core.interfaces.request_server import RefusalCode

NOW = datetime(2027, 1, 31, 12, tzinfo=UTC)
LATER, MUCH_LATER = NOW + timedelta(hours=5), NOW + timedelta(days=30)
S = StepStatus
YES = ApprovalCheck(issue_key="HR-1", plan_id="p", approved=True)


def _no(*codes: ViolationCode) -> ApprovalCheck:
    reasons = tuple(Violation(code=code, message="m") for code in codes)
    return ApprovalCheck(issue_key="HR-1", plan_id="p", approved=False, reasons=reasons)


def _step(
    name: str, status: StepStatus = S.PENDING, after: str = "", at: datetime | None = None
) -> StepState:
    needs = tuple(after.split())
    return StepState(
        id=name, kind=StepKind.ADD_GROUP, status=status, depends_on=needs, not_before=at
    )


def _history(*steps: StepState, mode: PolicyMode = PolicyMode.LIVE) -> PlanHistory:
    return PlanHistory(
        plan_id="p", issue_key="HR-1", mode=mode, server_time=NOW, steps=steps, events=()
    )


def _next(*steps: StepState, tried: tuple[str, ...] = ()) -> Decision:
    return decide(YES, _history(*steps), None, tried)


def test_steps_run_in_order_and_only_after_what_they_depend_on() -> None:
    assert _next(_step("a"), _step("b", after="a")).step_id == "a"
    assert _next(_step("a", S.DONE), _step("b", after="a")).step_id == "b"
    assert _next(_step("a", S.FAILED), _step("b", after="a"), tried=("a",)).wait_for == "person"


def test_a_step_that_is_ready_runs_before_the_agent_waits_for_another() -> None:
    assert _next(_step("a", at=LATER), _step("b")).step_id == "b"


def test_the_earliest_time_decides_when_to_come_back() -> None:
    steps = (_step("a", at=MUCH_LATER), _step("b", at=LATER), _step("c", after="b"))
    found = _next(*steps)
    assert (found.move, found.wait_for, found.until, found.report) == ("wait", "time", LATER, False)


def test_a_step_may_run_at_the_very_moment() -> None:
    assert _next(_step("a", at=NOW)).step_id == "a"


def test_time_does_not_help_a_step_whose_dependency_failed() -> None:
    steps = (_step("a", S.BLOCKED), _step("b", after="a", at=LATER))
    assert _next(*steps).wait_for == "person"


def test_a_running_step_is_left_to_whoever_runs_it() -> None:
    assert _next(_step("a", S.RUNNING)).wait_for == "person"


@pytest.mark.parametrize(
    ("mode", "move"), [(PolicyMode.DRY_RUN, "finish"), (PolicyMode.LIVE, "run")]
)
def test_a_simulated_step_is_finished_in_dry_run_only(mode: PolicyMode, move: str) -> None:
    assert decide(YES, _history(_step("a", S.SIMULATED), mode=mode), None, ()).move == move


def test_without_an_approval_nothing_runs() -> None:
    history = _history(_step("a"))
    waiting = decide(_no(ViolationCode.NOT_APPROVED), history, None, ())
    assert (waiting.move, waiting.wait_for, waiting.report) == ("wait", "approval", False)
    for code in ViolationCode:
        assert decide(_no(code), history, None, ()).move == "wait", code


@pytest.mark.parametrize("refused", [RefusalCode.FORM_CHANGED, RefusalCode.PLAN_SUPERSEDED])
def test_an_outdated_plan_is_replaced_only_while_nobody_approved_it(refused: RefusalCode) -> None:
    history = _history(_step("a"))
    assert decide(_no(ViolationCode.NOT_APPROVED), history, refused, ()).move == "replan"
    stuck = decide(_no(ViolationCode.FORM_CHANGED), history, refused, ())
    assert (stuck.move, stuck.wait_for, stuck.report) == ("wait", "person", True)


def test_a_finished_plan_is_finished_whatever_happened_to_the_approval() -> None:
    history = _history(_step("a", S.DONE))
    assert decide(_no(ViolationCode.NOT_APPROVED), history, RefusalCode.FORM_CHANGED, ()).move == (
        "finish"
    )
