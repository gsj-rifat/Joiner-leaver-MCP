# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""After the approval: what runs, what waits, and what a resumed run looks at again."""

from datetime import datetime
from pathlib import Path

import pytest

from jml_mcp.agent.run import Outcome
from jml_mcp.core.entities.plan import StepStatus

from ..execution_desk import BOSS, LEAVER
from .agent_desk import AgentDesk, berlin_evening


@pytest.mark.parametrize("dry_run", [True, False])
async def test_an_approved_joiner_is_finished_and_reported(tmp_path: Path, dry_run: bool) -> None:
    desk = AgentDesk(tmp_path, dry_run=dry_run)
    await desk.agent_run()
    desk.approve()
    assert (await desk.agent_run()).outcome is Outcome.FINISHED
    assert await desk.done_steps() == [f"s{n}" for n in range(1, 7)]
    assert len(desk.comments) == 2
    assert ("DRY RUN" in desk.comments[-1]) is dry_run
    assert (desk.directory.writes == 0) is dry_run


async def test_a_finished_ticket_is_left_alone(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.approve()
    await desk.agent_run()
    desk.called.clear()
    assert (await desk.agent_run()).outcome is Outcome.FINISHED
    assert desk.called == [] and len(desk.comments) == 2


async def test_a_leaver_waits_for_the_cutoff_and_then_for_the_hold_period(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path, LEAVER)
    desk.now = berlin_evening(1, 20)
    await desk.agent_run()
    desk.approve()
    first = await desk.agent_run()
    assert first.waiting_for == "time" and first.until is not None
    assert first.until == datetime.fromisoformat("2027-01-31T18:00+01:00")
    assert await desk.done_steps() == ["s6", "s7"]  # the two sub-tasks do not have to wait

    desk.now = berlin_evening(1, 31)
    second = await desk.agent_run()
    assert second.until == datetime.fromisoformat("2027-03-02T00:00+01:00")
    assert await desk.done_steps() == ["s6", "s7", "s1", "s2", "s3", "s4"]

    desk.now = berlin_evening(3, 2)
    assert (await desk.agent_run()).outcome is Outcome.FINISHED
    assert sorted(await desk.done_steps()) == [f"s{n}" for n in range(1, 8)]
    assert len(desk.comments) == 4  # the plan, and one result for each of the three days


async def test_a_run_that_comes_too_early_asks_the_server_and_changes_nothing(
    tmp_path: Path,
) -> None:
    desk = AgentDesk(tmp_path, LEAVER)
    desk.now = berlin_evening(1, 20)
    await desk.agent_run()
    desk.approve()
    await desk.agent_run()
    before = (await desk.done_steps(), desk.comments)
    desk.called.clear()
    assert (await desk.agent_run()).waiting_for == "time"
    assert "execute_step" not in desk.called  # not even tried, the server told the time
    assert (await desk.done_steps(), desk.comments) == before


async def test_an_approval_that_was_withdrawn_is_not_remembered(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path, LEAVER)
    desk.now = berlin_evening(1, 20)
    await desk.agent_run()
    desk.approve()
    await desk.agent_run()
    desk.tickets.set_status("HR-1", "Open", BOSS)
    desk.now = berlin_evening(1, 31)
    desk.called.clear()
    assert (await desk.agent_run()).waiting_for == "approval"
    assert "execute_step" not in desk.called
    assert "approve the newest plan" in desk.comments[-1]


async def test_a_form_changed_before_the_approval_gets_a_new_plan(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.set_form(start_date="2027-03-01")
    assert (await desk.agent_run()).waiting_for == "approval"
    assert len(desk.comments) == 2 and "2027-03-01" in desk.comments[-1]
    assert len(desk.llm.calls) == 2  # a new plan is read against the text again
    desk.approve()
    assert (await desk.agent_run()).outcome is Outcome.FINISHED


async def test_a_form_changed_after_the_approval_runs_nothing_and_is_reported(
    tmp_path: Path,
) -> None:
    desk = AgentDesk(tmp_path, LEAVER)
    desk.now = berlin_evening(1, 20)
    await desk.agent_run()
    desk.approve()
    desk.set_form(end_date="2027-01-15")
    desk.called.clear()
    assert (await desk.agent_run()).waiting_for == "person"
    assert "execute_step" not in desk.called and "FORM_CHANGED" in desk.comments[-1]
    desk.tickets.set_status("HR-1", "Open", BOSS)
    assert (await desk.agent_run()).waiting_for == "approval"
    assert "Plan for this leaver request" in desk.comments[-1]


@pytest.mark.parametrize("approver", ["acc-keller", "acc-nobody"])
async def test_a_wrong_approver_is_reported_and_nothing_runs(tmp_path: Path, approver: str) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.approve(by=approver)
    assert (await desk.agent_run()).waiting_for == "person"
    assert await desk.done_steps() == [] and "do not run" in desk.comments[-1]


async def test_a_ticket_approved_before_there_was_a_plan_needs_a_person(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    desk.approve()
    assert (await desk.agent_run()).waiting_for == "person"
    assert desk.comments == ()


async def test_a_failed_step_does_not_stop_the_others_and_is_tried_again_next_time(
    tmp_path: Path,
) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.approve()
    runs: list[str] = []

    def lose_the_third(name: str) -> None:
        if name == "execute_step":
            runs.append(name)
            desk.directory.lose_next_answer = len(runs) == 3  # s3, the first group

    desk.on_call = lose_the_third
    assert (await desk.agent_run()).waiting_for == "person"
    assert (await desk_statuses(desk))["s3"] is StepStatus.FAILED
    assert await desk.done_steps() == ["s1", "s2", "s4", "s5", "s6"]
    assert "failed, can be tried again" in desk.comments[-1]
    assert (await desk.agent_run()).outcome is Outcome.FINISHED


async def test_an_account_that_appeared_meanwhile_stops_every_step_that_needs_it(
    tmp_path: Path,
) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.approve()
    await desk.directory.create_user("lena.neu@test.example.com", "Somebody Else")
    assert (await desk.agent_run()).waiting_for == "person"
    assert await desk.done_steps() == ["s6"]  # the hardware sub-task needs no account
    assert "blocked, a person has to check it" in desk.comments[-1]


async def desk_statuses(desk: AgentDesk) -> dict[str, StepStatus]:
    desk.plan_id = (await desk.tickets.get_trail("HR-1")).plan_posts[-1].plan_id
    return await desk.statuses()
