# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""`execute_step` when something goes wrong: retries, lost answers, two calls at once."""

import asyncio

import pytest
from fastmcp.exceptions import ToolError

from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.interfaces.audit import AuditError
from jml_mcp.core.interfaces.directory import (
    DirectoryConflict,
    DirectoryError,
    DirectoryNotFound,
    DirectoryThrottled,
)
from jml_mcp.core.interfaces.plans import PlanStoreError

from ..execution_desk import LEAVER, NEW_USER, ExecutionDesk
from ..factories import USER

S = StepStatus


async def test_an_account_that_already_exists_is_left_alone_and_blocks_the_plan() -> None:
    desk = await ExecutionDesk().approved()
    await desk.directory.create_user(NEW_USER, "Lena Other")
    before = await desk.directory.get_account(NEW_USER)
    with pytest.raises(ToolError, match="already exists"):
        await desk.run("s1")
    for step_id in ("s2", "s3", "s4", "s5"):
        with pytest.raises(ToolError, match="DEPENDENCY_NOT_DONE"):
            await desk.run(step_id)
    writes = desk.directory.writes
    with pytest.raises(ToolError, match="already exists"):
        await desk.run("s1")
    assert desk.directory.writes == writes
    assert await desk.directory.get_account(NEW_USER) == before
    assert (await desk.statuses())["s1"] is S.BLOCKED


async def test_a_dry_run_reports_an_existing_account_too() -> None:
    desk = await ExecutionDesk(dry_run=True).approved()
    await desk.directory.create_user(NEW_USER, "Lena Other")
    with pytest.raises(ToolError, match="already exists"):
        await desk.run("s1")


async def test_a_lost_answer_on_creation_needs_a_person() -> None:
    """The server cannot tell its own account from somebody else's, so it does not go on."""
    desk = await ExecutionDesk().approved()
    desk.directory.lose_next_answer = True
    with pytest.raises(ToolError, match="could not be reached") as raised:
        await desk.run("s1")
    assert "lena" not in str(raised.value)
    assert (await desk.statuses())["s1"] is S.FAILED
    with pytest.raises(ToolError, match="already exists"):
        await desk.run("s1")
    assert (await desk.statuses())["s1"] is S.BLOCKED


async def test_a_lost_answer_on_a_group_is_settled_by_a_retry() -> None:
    desk = await ExecutionDesk().approved()
    await desk.run("s1")
    desk.directory.lose_next_answer = True
    with pytest.raises(ToolError):
        await desk.run("s3")
    (run,) = await desk.run("s3")
    assert (run.status, run.outcome) == (S.DONE, ChangeOutcome.ALREADY_DONE)


async def test_a_busy_directory_says_how_long_to_wait_and_the_step_can_be_retried() -> None:
    desk = await ExecutionDesk().approved()
    desk.directory.fail_next(DirectoryThrottled(7.2))
    with pytest.raises(ToolError, match="8 seconds"):
        await desk.run("s1")
    assert (await desk.statuses())["s1"] is S.FAILED
    assert [run.status for run in await desk.run("s1")] == [S.DONE]
    assert await desk.outcomes() == ["allowed", "error", "allowed", "done"]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (DirectoryNotFound("no GRP-X"), "no such user, group or licence"),
        (DirectoryConflict("no location for lena"), "refuses this change"),
    ],
)
async def test_an_error_that_a_retry_cannot_fix_does_not_read_like_an_outage(
    error: DirectoryError, message: str
) -> None:
    desk = await ExecutionDesk().approved()
    desk.directory.fail_next(error)
    with pytest.raises(ToolError, match=message) as raised:
        await desk.run("s1")
    assert str(error) not in str(raised.value)


async def test_a_failed_step_does_not_stop_the_steps_that_do_not_need_it() -> None:
    desk = await ExecutionDesk(LEAVER).approved()
    await desk.run("s1", "s2")
    desk.directory.fail_next(DirectoryError("down"))
    with pytest.raises(ToolError):
        await desk.run("s3")
    await desk.run("s4", "s5", "s6", "s7")
    assert {k: v for k, v in (await desk.statuses()).items() if v is not S.DONE} == {"s3": S.FAILED}
    account = await desk.directory.get_account(USER)
    assert account is not None and len(account.groups) == 1 and not account.licenses


async def test_of_two_calls_at_once_only_one_writes() -> None:
    desk = await ExecutionDesk().approved()
    desk.directory.hold = asyncio.Event()
    first = asyncio.create_task(desk.run("s1"))
    await desk.directory.arrived.wait()
    with pytest.raises(ToolError, match="running"):
        await desk.run("s1")
    desk.directory.hold.set()
    assert [run.status for run in await first] == [S.DONE]
    assert desk.directory.writes == 1


async def test_a_caller_that_goes_away_does_not_leave_a_step_half_recorded() -> None:
    desk = await ExecutionDesk().approved()
    desk.directory.hold = asyncio.Event()
    call = asyncio.create_task(desk.run("s1"))
    await desk.directory.arrived.wait()
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    desk.directory.hold.set()
    for _ in range(20):
        await asyncio.sleep(0)
    assert (await desk.statuses())["s1"] is S.DONE
    assert await desk.outcomes() == ["allowed", "done"]


class _SlowClaim(InMemoryPlanStore):
    """Like a database: the reservation is saved before the answer is back."""

    async def claim_step(self, plan_id: str, step_id: str, seen: StepStatus) -> None:
        await super().claim_step(plan_id, step_id, seen)
        await asyncio.sleep(0)


async def test_a_caller_that_goes_away_while_reserving_leaves_no_stuck_step() -> None:
    desk = ExecutionDesk()
    store = _SlowClaim()
    object.__setattr__(desk.planning, "plans", store)
    desk.break_part(plans=store)
    await desk.approved()
    call = asyncio.create_task(desk.run("s1"))
    while (await desk.statuses())["s1"] is S.PENDING:  # noqa: ASYNC110
        await asyncio.sleep(0)
    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    for _ in range(20):
        await asyncio.sleep(0)
    assert (await desk.statuses())["s1"] is S.DONE


async def test_a_bug_leaves_a_failed_step_and_not_a_running_one() -> None:
    desk = await ExecutionDesk().approved()
    working = desk.execution.writer_for_plan

    def broken() -> object:
        raise RuntimeError("bug")

    desk.break_part(writer_for_plan=broken)
    with pytest.raises(RuntimeError):
        await desk.run("s1")
    assert (await desk.statuses())["s1"] is S.FAILED
    desk.break_part(writer_for_plan=working)
    assert [run.status for run in await desk.run("s1")] == [S.DONE]


class _BrokenAudit(InMemoryAuditStore):
    def __init__(self, broken: AuditOutcome) -> None:
        super().__init__()
        self.broken: AuditOutcome | None = broken

    async def _append(self, event: AuditEvent) -> None:
        if event.outcome is self.broken:
            raise AuditError("disk full at /secret")
        await super()._append(event)


async def test_nothing_runs_if_the_audit_log_cannot_be_written() -> None:
    desk = await ExecutionDesk().approved()
    audit = _BrokenAudit(AuditOutcome.ALLOWED)
    desk.break_part(audit=audit)
    with pytest.raises(ToolError, match="audit log") as raised:
        await desk.run("s1")
    assert "secret" not in str(raised.value)
    assert desk.directory.writes == 0
    audit.broken = None
    assert [run.status for run in await desk.run("s1")] == [S.DONE]


async def test_a_change_whose_result_cannot_be_logged_is_reported_as_made() -> None:
    desk = await ExecutionDesk().approved()
    desk.break_part(audit=_BrokenAudit(AuditOutcome.DONE))
    with pytest.raises(ToolError, match="change was made"):
        await desk.run("s1")
    assert (await desk.statuses())["s1"] is S.DONE


class _CannotFinish(InMemoryPlanStore):
    async def finish_step(self, plan_id: str, step_id: str, result: StepStatus) -> None:
        raise PlanStoreError("disk full")


async def test_a_status_that_cannot_be_saved_keeps_the_step_reserved_and_is_logged() -> None:
    """Nobody can run it a second time, and the log still says that the change was made."""
    desk = ExecutionDesk()
    store = _CannotFinish()
    object.__setattr__(desk.planning, "plans", store)
    desk.break_part(plans=store)
    await desk.approved()
    with pytest.raises(ToolError, match="change was made"):
        await desk.run("s1")
    assert (await desk.statuses())["s1"] is S.RUNNING
    assert await desk.outcomes() == ["allowed", "done"]
    with pytest.raises(ToolError, match="running"):
        await desk.run("s1")
