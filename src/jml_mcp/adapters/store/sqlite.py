# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Opens the plan store and the audit log in one SQLite file, and tidies up after a crash."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from jml_mcp.adapters.store.sqlite_audit import SqliteAuditStore, insert_event
from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.adapters.store.sqlite_plans import SqlitePlanStore
from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.logic.idempotency import idempotency_key
from jml_mcp.core.logic.settings_builder import ConfigError

_RUNNING = (
    "SELECT steps.plan_id, step_id, plan_hash FROM steps JOIN plans USING(plan_id)"
    " WHERE status = ? ORDER BY steps.rowid"
)
_RELEASE = "UPDATE steps SET status = ? WHERE status = ?"


@dataclass(frozen=True)
class Stores:
    database: Database
    plans: SqlitePlanStore
    audit: SqliteAuditStore

    def close(self) -> None:
        self.database.close()


def open_stores(path: Path) -> Stores:
    """Raises `ConfigError` if the file cannot be used, so the server never starts on a bad one."""
    database = Database(path)
    try:
        database.run_now(_release_interrupted)
    except sqlite3.Error:
        database.close()
        raise ConfigError("the file in DATABASE_PATH cannot be used") from None
    return Stores(database, SqlitePlanStore(database), SqliteAuditStore(database))


def _release_interrupted(connection: sqlite3.Connection) -> None:
    """Only one server can hold the file, so a step that still runs now was cut off by a crash.

    It becomes `failed`, like a change whose answer was lost: it may have happened, and a retry
    settles it. Entry and status are one transaction, so a step is never released silently.
    """
    for plan_id, step_id, plan_hash in connection.execute(_RUNNING, (StepStatus.RUNNING,)):
        event = AuditEvent(
            event_id=uuid4().hex,
            plan_id=plan_id,
            step_id=step_id,
            timestamp=datetime.now(UTC),
            actor="jml-mcp",
            action="execute_step",
            outcome=AuditOutcome.ERROR,
            reason="INTERRUPTED",
            details={"key": idempotency_key(plan_hash, step_id)},
        )
        insert_event(connection, event)
    connection.execute(_RELEASE, (StepStatus.FAILED, StepStatus.RUNNING))
