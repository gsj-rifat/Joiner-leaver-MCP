# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import sqlite3
from collections.abc import Callable

from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.core.entities.plan import Plan, StepStatus, StoredPlan
from jml_mcp.core.interfaces.plans import (
    PlanCorrupted,
    PlanExists,
    PlanNotFound,
    PlanStore,
    PlanStoreError,
    StepNotFree,
)

_MOVE = "UPDATE steps SET status = ? WHERE plan_id = ? AND step_id = ? AND status = ?"
# CASE, because a damaged row that is no JSON would otherwise fail the whole search.
_FIND_NEWEST = """SELECT plan_id, plan_hash FROM plans
 WHERE CASE WHEN json_valid(content) THEN json_extract(content, '$.issue_key') END = ?
 ORDER BY rowid DESC LIMIT 1"""
_FIND_STARTED = "SELECT 1 FROM steps WHERE plan_id = ? AND status <> ? LIMIT 1"
_FIND_STEP = "SELECT 1 FROM steps WHERE plan_id = ? AND step_id = ?"


class SqlitePlanStore(PlanStore):
    """Keeps plans in a file. The content is written once, only the status of a step changes."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def _run[T](self, work: Callable[[sqlite3.Connection], T]) -> T:
        try:
            return await self._database.run(work)
        except UnicodeEncodeError:  # an id that no database can hold, so nothing has it
            raise PlanNotFound("no such plan or step") from None
        except sqlite3.Error:
            raise PlanStoreError("the database could not do it") from None

    async def _insert(self, record: StoredPlan) -> None:
        await self._run(lambda connection: _write(connection, record))

    async def _insert_or_find(self, record: StoredPlan) -> str:
        def work(connection: sqlite3.Connection) -> str:
            newest = connection.execute(_FIND_NEWEST, (record.plan.issue_key,)).fetchone()
            if newest is not None and newest[1] == record.plan_hash:
                started = (newest[0], StepStatus.PENDING.value)
                if connection.execute(_FIND_STARTED, started).fetchone() is None:
                    return str(newest[0])
            _write(connection, record)
            return record.plan.plan_id

        return await self._run(work)

    async def _newest_id(self, issue_key: str) -> str | None:
        def work(connection: sqlite3.Connection) -> str | None:
            newest = connection.execute(_FIND_NEWEST, (issue_key,)).fetchone()
            return None if newest is None else str(newest[0])

        return await self._run(work)

    async def _load(self, plan_id: str) -> StoredPlan:
        def work(connection: sqlite3.Connection) -> tuple[tuple[str, str] | None, dict[str, str]]:
            find_plan = "SELECT plan_hash, content FROM plans WHERE plan_id = ?"
            find_steps = "SELECT step_id, status FROM steps WHERE plan_id = ?"
            plan = connection.execute(find_plan, (plan_id,)).fetchone()
            return plan, dict(connection.execute(find_steps, (plan_id,)).fetchall())

        row, statuses = await self._run(work)
        if row is None:
            raise PlanNotFound("no such plan")
        try:
            return _read(row[0], row[1], statuses)
        except ValueError:  # pydantic's error is one too, and it would show the content
            raise PlanCorrupted("the stored plan cannot be read") from None

    async def _move_step(
        self, plan_id: str, step_id: str, seen: StepStatus, new: StepStatus
    ) -> None:
        def work(connection: sqlite3.Connection) -> None:
            # The check and the write are one statement, so two calls cannot both move the step.
            moved = connection.execute(_MOVE, (new.value, plan_id, step_id, seen.value)).rowcount
            if moved == 1:
                return
            if connection.execute(_FIND_STEP, (plan_id, step_id)).fetchone() is None:
                raise PlanNotFound("no such plan or step")
            raise StepNotFree("the step has another status")

        await self._run(work)


def _write(connection: sqlite3.Connection, record: StoredPlan) -> None:
    plan = record.plan
    row = (plan.plan_id, record.plan_hash, plan.model_dump_json())
    try:
        connection.execute("INSERT INTO plans VALUES(?, ?, ?)", row)
    except sqlite3.IntegrityError:
        raise PlanExists("a plan with this id is already stored") from None
    steps = [(plan.plan_id, step.id, step.status.value) for step in plan.steps]
    connection.executemany("INSERT INTO steps VALUES(?, ?, ?)", steps)


def _read(plan_hash: str, content: str, statuses: dict[str, str]) -> StoredPlan:
    plan = Plan.model_validate_json(content)
    if {step.id for step in plan.steps} != set(statuses):
        raise ValueError("the steps do not fit the plan")
    steps = tuple(
        step.model_copy(update={"status": StepStatus(statuses[step.id])}) for step in plan.steps
    )
    return StoredPlan(plan=plan.model_copy(update={"steps": steps}), plan_hash=plan_hash)
