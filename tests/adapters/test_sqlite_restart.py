# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What is left after the server stopped, also when it was killed in the middle of a step."""

import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError

from jml_mcp.adapters.store.sqlite import Stores, open_stores
from jml_mcp.core.entities.audit import AuditOutcome
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.logic.idempotency import idempotency_key
from jml_mcp.core.logic.settings_builder import ConfigError

from ..execution_desk import NEW_USER, ExecutionDesk
from ..factories import PlanFactory, StepFactory

S = StepStatus
# Runs as a server of its own: reserves s2 of the stored plan, says so, and then hangs.
HANGS_IN_A_STEP = """
import asyncio, sys, time
from pathlib import Path
from jml_mcp.adapters.store.sqlite import open_stores
from jml_mcp.core.entities.plan import StepStatus
stores = open_stores(Path(sys.argv[1]))
asyncio.run(stores.plans.claim_step("plan-1", "s2", StepStatus.PENDING))
print("reserved", flush=True)
time.sleep(60)
"""


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "jml.db"


def _kill_a_server_in_a_step(path: Path) -> None:
    """While it still runs, it also shows that no second server can use the file."""
    command = [sys.executable, "-c", HANGS_IN_A_STEP, str(path)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as server:  # noqa: S603
        assert server.stdout is not None and server.stdout.readline().strip() == "reserved"
        with pytest.raises(ConfigError, match="another server"):
            open_stores(path)
        server.kill()


async def _statuses(stores: Stores, plan_id: str = "plan-1") -> list[StepStatus]:
    return [step.status for step in (await stores.plans.get(plan_id)).plan.steps]


async def test_a_killed_server_leaves_a_failed_step_and_an_entry_that_says_why(
    path: Path, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    stores = open_stores(path)
    saved = await stores.plans.save(make_plan(steps=(make_step("s1"), make_step("s2"))))
    await stores.plans.claim_step("plan-1", "s1", S.PENDING)
    await stores.plans.finish_step("plan-1", "s1", S.DONE)
    stores.close()
    _kill_a_server_in_a_step(path)
    stores = open_stores(path)
    assert await _statuses(stores) == [S.DONE, S.FAILED]
    (event,) = await stores.audit.events("plan-1")
    assert (event.step_id, event.outcome, event.reason) == ("s2", AuditOutcome.ERROR, "INTERRUPTED")
    assert event.details == {"key": idempotency_key(saved.plan_hash, "s2")}


async def test_a_normal_restart_changes_and_logs_nothing(
    path: Path, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    results = [S.DONE, S.SIMULATED, S.FAILED, S.BLOCKED]
    stores = open_stores(path)
    await stores.plans.save(make_plan(steps=tuple(make_step(f"s{n}") for n in range(5))))
    for number, result in enumerate(results):
        await stores.plans.claim_step("plan-1", f"s{number}", S.PENDING)
        await stores.plans.finish_step("plan-1", f"s{number}", result)
    before = await stores.plans.get("plan-1")
    for _ in range(2):
        stores.close()
        stores = open_stores(path)
        assert await stores.plans.get("plan-1") == before
        assert await stores.audit.events("plan-1") == ()


async def _restart(desk: ExecutionDesk, path: Path, stores: Stores | None = None) -> Stores:
    """A new server on the same file. Directory and ticket live elsewhere, so they stay."""
    if stores is not None:
        stores.close()
    stores = open_stores(path)
    object.__setattr__(desk.planning, "plans", stores.plans)
    desk.audit = stores.audit
    desk.break_part(plans=stores.plans, audit=stores.audit)
    return stores


async def test_an_approved_plan_goes_on_after_a_restart(path: Path) -> None:
    desk = ExecutionDesk()
    stores = await _restart(desk, path)
    await desk.approved()
    await desk.run("s1", "s2")
    await _restart(desk, path, stores)
    await desk.run("s1", "s2", "s3", "s4", "s5", "s6")
    assert set((await desk.statuses()).values()) == {S.DONE}
    assert await desk.outcomes() == ["allowed", "done"] * 6


async def test_a_group_added_just_before_the_crash_is_settled_by_a_retry(path: Path) -> None:
    desk = ExecutionDesk()
    stores = await _restart(desk, path)
    await desk.approved()
    await desk.run("s1")
    await stores.plans.claim_step(desk.plan_id, "s3", S.PENDING)
    await desk.directory.add_group(NEW_USER, "GRP-Staff")
    await _restart(desk, path, stores)
    (run,) = await desk.run("s3")
    assert (run.status, run.outcome) == (S.DONE, ChangeOutcome.ALREADY_DONE)


async def test_an_account_created_just_before_the_crash_needs_a_person(path: Path) -> None:
    desk = ExecutionDesk()
    stores = await _restart(desk, path)
    await desk.approved()
    await stores.plans.claim_step(desk.plan_id, "s1", S.PENDING)
    await desk.directory.create_user(NEW_USER, "Lena Neu")
    await _restart(desk, path, stores)
    with pytest.raises(ToolError, match="already exists"):
        await desk.run("s1")
    assert (await desk.statuses())["s1"] is S.BLOCKED


def _damage_plan_1(connection: sqlite3.Connection) -> None:
    """The trigger comes back afterwards, because a file without it is refused at the start."""
    query = "SELECT sql FROM sqlite_schema WHERE name = 'plans_no_update'"
    (trigger,) = connection.execute(query).fetchone()
    connection.execute("DROP TRIGGER plans_no_update")
    connection.execute("UPDATE plans SET content = 'x' WHERE plan_id = 'plan-1'")
    connection.execute(trigger)


async def test_a_damaged_plan_does_not_stop_the_start(path: Path, make_plan: PlanFactory) -> None:
    """The other plans still work. The damaged one is refused when somebody asks for it."""
    stores = open_stores(path)
    await stores.plans.save(make_plan(plan_id="plan-1"))
    await stores.plans.save(make_plan(plan_id="plan-2"))
    for plan_id in ("plan-1", "plan-2"):
        await stores.plans.claim_step(plan_id, "s1", S.PENDING)
    stores.database.run_now(_damage_plan_1)
    stores.close()
    assert await _statuses(open_stores(path), "plan-2") == [S.FAILED]
