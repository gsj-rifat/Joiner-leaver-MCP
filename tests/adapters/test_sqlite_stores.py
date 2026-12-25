# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What only the SQLite stores can run into: damaged rows, a lost file, and direct changes."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from jml_mcp.adapters.store.sqlite_audit import SqliteAuditStore
from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.adapters.store.sqlite_plans import SqlitePlanStore
from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.interfaces.audit import AuditError
from jml_mcp.core.interfaces.plans import PlanCorrupted, PlanStoreError

from ..factories import PlanFactory, StepFactory

EVENT = AuditEvent(
    event_id="e1",
    plan_id="plan-1",
    timestamp=datetime(2026, 12, 24, 12, 0, tzinfo=UTC),
    actor="jml-mcp",
    action="execute_step",
    outcome=AuditOutcome.ALLOWED,
)


@pytest.fixture
def database(tmp_path: Path) -> Database:
    return Database(tmp_path / "jml.db")


def _run(database: Database, *statements: str) -> None:
    for statement in statements:
        database.run_now(lambda connection, sql=statement: connection.execute(sql))


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE plans SET content = 'no json, secret'",
        "UPDATE plans SET content = replace(content, 'max.muster', 'other.person')",
        "UPDATE plans SET plan_hash = 'x'",
        "UPDATE steps SET status = 'finished'",
        "UPDATE steps SET step_id = 's9' WHERE step_id = 's1'",
        "DELETE FROM steps WHERE step_id = 's2'",
    ],
)
async def test_a_changed_plan_is_never_handed_on(
    database: Database, make_plan: PlanFactory, make_step: StepFactory, change: str
) -> None:
    store = SqlitePlanStore(database)
    await store.save(make_plan(steps=(make_step("s1"), make_step("s2"))))
    _run(database, "DROP TRIGGER plans_no_update", change)
    with pytest.raises(PlanCorrupted) as raised:
        await store.get("plan-1")
    assert "secret" not in str(raised.value)


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE audit SET event = '{}'",
        "DELETE FROM audit",
        "INSERT OR REPLACE INTO audit(event_id, plan_id, event) VALUES('e1', 'plan-1', '{}')",
        "INSERT OR REPLACE INTO audit VALUES(1, 'e2', 'plan-1', '{}')",
        "UPDATE plans SET plan_hash = 'x'",
    ],
)
async def test_the_database_itself_refuses_to_change_an_event_or_a_plan(
    database: Database, make_plan: PlanFactory, change: str
) -> None:
    audit = SqliteAuditStore(database)
    await audit.append(EVENT)
    await SqlitePlanStore(database).save(make_plan())
    with pytest.raises(sqlite3.IntegrityError):
        _run(database, change)
    assert await audit.events("plan-1") == (EVENT,)


async def test_a_damaged_event_is_an_error_and_not_a_gap(database: Database) -> None:
    audit = SqliteAuditStore(database)
    await audit.append(EVENT)
    _run(database, "INSERT INTO audit(event_id, plan_id, event) VALUES('e2', 'plan-1', 'secret')")
    with pytest.raises(AuditError) as raised:
        await audit.events("plan-1")
    assert "secret" not in str(raised.value)


async def test_a_lost_database_is_a_store_error_for_every_call(
    database: Database, make_plan: PlanFactory
) -> None:
    plans, audit = SqlitePlanStore(database), SqliteAuditStore(database)
    database.close()
    for call in (
        plans.save(make_plan()),
        plans.get("plan-1"),
        plans.claim_step("plan-1", "s1", StepStatus.PENDING),
        plans.finish_step("plan-1", "s1", StepStatus.DONE),
    ):
        with pytest.raises(PlanStoreError):
            await call
    with pytest.raises(AuditError):
        await audit.append(EVENT)
    with pytest.raises(AuditError):
        await audit.events("plan-1")


async def test_a_damaged_plan_is_not_reused_and_does_not_block_its_ticket(
    database: Database, make_plan: PlanFactory
) -> None:
    store = SqlitePlanStore(database)
    await store.save_or_reuse(make_plan())
    _run(database, "DROP TRIGGER plans_no_update", "UPDATE plans SET content = 'no json'")
    fresh = await store.save_or_reuse(make_plan(plan_id="plan-2"))
    assert fresh.plan.plan_id == "plan-2"
    assert await store.save_or_reuse(make_plan(plan_id="plan-3")) == fresh


async def test_a_plan_saved_before_a_restart_is_reused(
    tmp_path: Path, make_plan: PlanFactory
) -> None:
    """The caller crashed with the server, before it could note the plan id."""
    first = Database(tmp_path / "jml.db")
    saved = await SqlitePlanStore(first).save_or_reuse(make_plan())
    first.close()
    again = SqlitePlanStore(Database(tmp_path / "jml.db"))
    assert await again.save_or_reuse(make_plan(plan_id="plan-2")) == saved
