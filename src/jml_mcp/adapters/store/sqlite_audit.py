# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import sqlite3
from collections.abc import Callable

from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.core.entities.audit import AuditEvent
from jml_mcp.core.interfaces.audit import AuditError, AuditStore


def insert_event(connection: sqlite3.Connection, event: AuditEvent) -> None:
    connection.execute(
        "INSERT INTO audit(event_id, plan_id, event) VALUES(?, ?, ?)",
        (event.event_id, event.plan_id, event.model_dump_json()),
    )


class SqliteAuditStore(AuditStore):
    """Keeps events in a file. The database refuses to change or delete one."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def _run[T](self, work: Callable[[sqlite3.Connection], T]) -> T:
        try:
            return await self._database.run(work)
        except sqlite3.IntegrityError:
            raise AuditError("an event with this id is already written") from None
        except sqlite3.Error:
            raise AuditError("the database could not do it") from None

    async def _append(self, event: AuditEvent) -> None:
        await self._run(lambda connection: insert_event(connection, event))

    async def events(self, plan_id: str) -> tuple[AuditEvent, ...]:
        query = "SELECT event FROM audit WHERE plan_id = ? ORDER BY position"
        try:
            rows = await self._run(lambda c: c.execute(query, (plan_id,)).fetchall())
        except UnicodeEncodeError:  # an id that no database can hold, so nothing has it
            return ()
        try:
            return tuple(AuditEvent.model_validate_json(event) for (event,) in rows)
        except ValueError:  # pydantic's error is one too, and it would show the content
            raise AuditError("a stored event cannot be read") from None
