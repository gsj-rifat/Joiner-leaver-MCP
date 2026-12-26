# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A repeated call leaves nothing twice, and a changed request form needs a new approval."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.entities.policy import PolicyMode
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.tools.approval import check_approval, post_plan
from jml_mcp.tools.execute import execute_step, get_audit

from ..execution_desk import BOSS, JOINER, LEAVER, ExecutionDesk
from ..factories import USER
from ..planning import make_approvals

CUTOFF = datetime(2027, 1, 31, 17, 0, tzinfo=UTC)  # 18:00 in Berlin


def _change_form(desk: ExecutionDesk, fields: dict[str, str]) -> None:
    desk.tickets.set_fields("HR-1", TicketFields.model_validate(fields))


async def test_planning_again_returns_the_plan_nobody_started() -> None:
    desk = ExecutionDesk()
    await desk.plan()
    first = desk.plan_id
    await desk.plan()
    assert desk.plan_id == first


async def test_a_plan_with_a_step_that_ran_is_not_handed_out_again() -> None:
    """The sub-task changes nothing in the directory, so the new plan has the same content."""
    desk = await ExecutionDesk().approved()
    first = desk.plan_id
    await desk.run("s6")
    await desk.plan()
    assert desk.plan_id != first
    assert set((await desk.statuses()).values()) == {StepStatus.PENDING}


async def test_an_approval_covers_one_plan_and_not_its_twin() -> None:
    desk = await ExecutionDesk().approved()
    await desk.run("s6")
    await desk.plan()
    writes = desk.directory.writes
    with pytest.raises(ToolError, match="PLAN_MISMATCH"):
        await desk.run("s1")
    assert desk.directory.writes == writes


async def test_posting_again_after_the_approval_is_a_repeat_and_not_a_new_plan() -> None:
    """The caller may have crashed after posting, and a person approved in the meantime."""
    desk = await ExecutionDesk().approved()
    posted = await post_plan(make_approvals(desk.planning, desk.tickets), desk.plan_id)
    assert posted.already_posted
    assert len(desk.tickets.plan_texts("HR-1")) == 1


@pytest.mark.parametrize(
    ("before", "change"),
    [
        (LEAVER, {"end_date": "2027-12-31"}),
        (LEAVER, {"end_date": "2027-01-15"}),
        (LEAVER, {"person_name": "Erika Muster"}),
        (LEAVER, {"request_type": "joiner"}),
        (LEAVER, {"role": "sales"}),
        (LEAVER, {"upn": "max.muster@test.example.com"}),
        (JOINER, {"start_date": "2027-03-01"}),
        (JOINER, {"role": ""}),
    ],
)
async def test_a_form_changed_after_the_approval_stops_every_step(
    before: dict[str, str], change: dict[str, str]
) -> None:
    desk = await ExecutionDesk(before).approved()
    _change_form(desk, before | change)
    for step_id in await desk.statuses():
        with pytest.raises(ToolError, match="FORM_CHANGED"):
            await desk.run(step_id)
    assert desk.directory.writes == 0
    assert await desk.subtasks.topics("HR-1") == frozenset()
    history = await get_audit(desk.execution, desk.plan_id)
    assert all("FORM_CHANGED" in event.reason for event in history.events)
    assert history.events[0].reason == "FORM_CHANGED"  # nothing else was wrong


async def test_a_form_changed_half_way_stops_the_rest() -> None:
    """The licence step waits for weeks, so this is when a change is likely."""
    desk = await ExecutionDesk(LEAVER).approved()
    await desk.run("s1", "s2")
    _change_form(desk, LEAVER | {"end_date": "2027-12-31"})
    with pytest.raises(ToolError, match="FORM_CHANGED"):
        await desk.run("s5")


async def test_the_approval_check_reports_a_changed_form() -> None:
    desk = await ExecutionDesk(LEAVER).approved()
    approvals = make_approvals(desk.planning, desk.tickets)
    _change_form(desk, LEAVER | {"end_date": "2027-12-31"})
    answer = await check_approval(approvals, desk.plan_id)
    assert not answer.approved
    assert [reason.code for reason in answer.reasons] == ["FORM_CHANGED"]
    _change_form(desk, LEAVER)
    assert (await check_approval(approvals, desk.plan_id)).approved


async def test_a_plan_of_an_older_form_cannot_be_posted() -> None:
    desk = ExecutionDesk(LEAVER)
    await desk.plan()
    _change_form(desk, LEAVER | {"end_date": "2027-12-31"})
    with pytest.raises(ToolError, match="form changed"):
        await post_plan(make_approvals(desk.planning, desk.tickets), desk.plan_id)
    assert desk.tickets.plan_texts("HR-1") == ()


async def test_a_new_plan_and_approval_settle_a_changed_form() -> None:
    desk = await ExecutionDesk(LEAVER).approved()
    old = desk.plan_id
    _change_form(desk, LEAVER | {"end_date": "2027-03-31"})
    desk.tickets.set_status("HR-1", "Open", BOSS)
    await desk.approved()
    assert desk.plan_id != old
    await desk.run("s1")
    with pytest.raises(ToolError, match="HASH_MISMATCH"):
        await execute_step(desk.execution, old, "s2")


async def _two_plans(*, post_first: bool) -> tuple[ExecutionDesk, str]:
    """The account got a group between the two plans, so only the newer one removes it."""
    desk = ExecutionDesk(LEAVER)
    await desk.directory.remove_group(USER, "GRP-Sales")
    await desk.plan()
    older = desk.plan_id
    approvals = make_approvals(desk.planning, desk.tickets)
    if post_first:
        await post_plan(approvals, older)
    await desk.directory.add_group(USER, "GRP-Sales")
    await desk.post()
    assert desk.plan_id != older
    return desk, older


@pytest.mark.parametrize("post_first", [True, False])
async def test_a_late_repeat_cannot_put_an_older_plan_up_for_approval(post_first: bool) -> None:
    desk, older = await _two_plans(post_first=post_first)
    comments = desk.tickets.plan_texts("HR-1")
    with pytest.raises(ToolError, match=r"^PLAN_SUPERSEDED: "):
        await post_plan(make_approvals(desk.planning, desk.tickets), older)
    assert desk.tickets.plan_texts("HR-1") == comments
    desk.tickets.set_status("HR-1", "Approved", BOSS)
    await desk.run("s1")  # the approval is for the newer plan


async def test_the_plan_on_the_ticket_can_be_repeated_while_a_newer_draft_exists() -> None:
    """Nothing is posted, so nothing is replaced. The newer draft was never shown to anybody."""
    desk = await ExecutionDesk(LEAVER).post()
    shown = desk.plan_id
    await desk.directory.remove_group(USER, "GRP-Sales")
    await desk.plan()
    assert desk.plan_id != shown
    approvals = make_approvals(desk.planning, desk.tickets)
    assert (await post_plan(approvals, shown)).already_posted


async def test_a_form_that_is_changed_and_restored_does_not_get_the_ticket_stuck() -> None:
    desk = await ExecutionDesk(LEAVER).post()
    first = desk.plan_id
    _change_form(desk, LEAVER | {"end_date": "2027-03-31"})
    await desk.post()
    _change_form(desk, LEAVER)
    await desk.approved()
    assert desk.plan_id != first
    await desk.run("s1")


async def test_the_history_says_whether_a_simulated_step_counts() -> None:
    """In live mode a simulated step is still to be done, so the caller has to know the mode."""
    desk = await ExecutionDesk(JOINER, dry_run=True).approved()
    await desk.run("s1", "s2")
    assert (await get_audit(desk.execution, desk.plan_id)).mode is PolicyMode.DRY_RUN
    desk.go_live()
    history = await get_audit(desk.execution, desk.plan_id)
    assert history.mode is PolicyMode.LIVE
    assert history.steps[0].status is StepStatus.SIMULATED
    with pytest.raises(ToolError, match="DEPENDENCY_NOT_DONE"):
        await desk.run("s2")


async def test_the_history_says_when_each_step_may_run() -> None:
    """Enough to plan the next look without reading the text of an error."""
    desk = await ExecutionDesk(LEAVER).approved()
    desk.now = CUTOFF - timedelta(hours=1)
    history = await get_audit(desk.execution, desk.plan_id)
    assert history.server_time == desk.now
    steps = {step.id: step for step in history.steps}
    assert steps["s1"].not_before == CUTOFF and steps["s1"].depends_on == ()
    assert steps["s2"].depends_on == ("s1",)
    hold_over = datetime(2027, 3, 2, 0, 0, tzinfo=ZoneInfo("Europe/Berlin"))
    assert steps["s5"].not_before == hold_over


async def test_what_the_history_calls_ready_is_what_really_runs() -> None:
    desk = await ExecutionDesk(LEAVER).approved()
    desk.now = CUTOFF - timedelta(hours=1)
    history = await get_audit(desk.execution, desk.plan_id)
    for step in history.steps:
        early = step.not_before is not None and step.not_before > history.server_time
        if early or step.depends_on:
            with pytest.raises(ToolError, match=r"TOO_EARLY|DEPENDENCY_NOT_DONE"):
                await desk.run(step.id)
        else:
            await desk.run(step.id)
    assert {s for s, status in (await desk.statuses()).items() if status is StepStatus.DONE} == {
        "s6",
        "s7",
    }
