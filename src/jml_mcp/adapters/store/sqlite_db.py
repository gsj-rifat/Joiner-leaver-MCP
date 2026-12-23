# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""One SQLite file for everything the server has to remember. Uses only the standard library."""

import asyncio
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from jml_mcp.core.logic.settings_builder import ConfigError

VERSION = 1
_LOCK_WAIT_SECONDS = 2.0
_SETTINGS = (
    "PRAGMA locking_mode = EXCLUSIVE",  # one server per file, the lock ends with the process
    "PRAGMA synchronous = EXTRA",  # FULL is not promised to survive a power cut
    "PRAGMA recursive_triggers = ON",  # or INSERT OR REPLACE would get around the triggers
)
_SCHEMA = (
    "CREATE TABLE plans(plan_id TEXT PRIMARY KEY, plan_hash TEXT NOT NULL, content TEXT NOT NULL)"
    " STRICT",
    "CREATE TABLE steps(plan_id TEXT NOT NULL, step_id TEXT NOT NULL, status TEXT NOT NULL,"
    " PRIMARY KEY(plan_id, step_id)) STRICT",
    "CREATE TABLE audit(position INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL UNIQUE,"
    " plan_id TEXT NOT NULL, event TEXT NOT NULL) STRICT",
    "CREATE INDEX audit_by_plan ON audit(plan_id)",
    "CREATE TRIGGER plans_no_update BEFORE UPDATE ON plans"
    " BEGIN SELECT RAISE(ABORT, 'a stored plan never changes'); END",
    "CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit"
    " BEGIN SELECT RAISE(ABORT, 'the audit log is append-only'); END",
    "CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit"
    " BEGIN SELECT RAISE(ABORT, 'the audit log is append-only'); END",
    f"PRAGMA user_version = {VERSION}",
)


class Database:
    """Opens the file at startup, so this is deliberately synchronous, and locks it for as long as
    the server runs. A file it does not know is refused and not touched."""

    def __init__(self, path: Path) -> None:
        self._turn = threading.Lock()  # the threads of `run` share one connection
        try:
            self._connection = sqlite3.connect(
                path, timeout=_LOCK_WAIT_SECONDS, autocommit=True, check_same_thread=False
            )
        except sqlite3.Error:
            raise ConfigError("the file in DATABASE_PATH cannot be opened") from None
        try:
            self._prepare()
        except BaseException:
            self._connection.close()
            raise

    def _prepare(self) -> None:
        try:
            for setting in _SETTINGS:
                self._connection.execute(setting)
            self.run_now(_check_or_create)  # takes the lock, which then stays
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                raise ConfigError("the file in DATABASE_PATH is used by another server") from None
            raise ConfigError("the file in DATABASE_PATH cannot be used") from None
        except sqlite3.Error:
            raise ConfigError("the file in DATABASE_PATH cannot be used") from None

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        self._connection.execute("BEGIN EXCLUSIVE")
        try:
            yield self._connection
            self._connection.execute("COMMIT")
        except BaseException:
            if self._connection.in_transaction:
                self._connection.execute("ROLLBACK")
            raise

    def run_now[T](self, work: Callable[[sqlite3.Connection], T]) -> T:
        """Do the work in one transaction: all of it is kept, or nothing."""
        with self._turn, self._transaction() as connection:
            return work(connection)

    async def run[T](self, work: Callable[[sqlite3.Connection], T]) -> T:
        """The same in a thread, so that a slow disk does not stop the server."""
        return await asyncio.to_thread(self.run_now, work)

    def close(self) -> None:
        with self._turn:
            self._connection.close()


def _check_or_create(connection: sqlite3.Connection) -> None:
    (version,) = connection.execute("PRAGMA user_version").fetchone()
    (tables,) = connection.execute("SELECT count(*) FROM sqlite_schema").fetchone()
    if version == 0 and tables == 0:
        for statement in _SCHEMA:
            connection.execute(statement)
    elif version == 0:
        raise ConfigError("the file in DATABASE_PATH is not a jml-mcp database")
    elif version != VERSION:
        raise ConfigError("the file in DATABASE_PATH has a version this server does not know")
    elif _layout(connection) != _expected_layout():
        raise ConfigError("the file in DATABASE_PATH does not have the tables of its version")
    elif not _is_sound(connection):
        raise ConfigError("the file in DATABASE_PATH is damaged")


def _layout(connection: sqlite3.Connection) -> list[tuple[str, str]]:
    """Every table, index and trigger with its full definition, without SQLite's own ones."""
    query = "SELECT name, sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' ORDER BY name"
    return connection.execute(query).fetchall()


def _expected_layout() -> list[tuple[str, str]]:
    """Built from the same statements, so it can never differ from what a new file gets."""
    with closing(sqlite3.connect(":memory:", autocommit=True)) as fresh:
        for statement in _SCHEMA:
            fresh.execute(statement)
        return _layout(fresh)


def _is_sound(connection: sqlite3.Connection) -> bool:
    """Reads every page. A bad one is reported as a row or as an error, depending on where it is."""
    try:
        return connection.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    except sqlite3.DatabaseError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_CORRUPT:
            return False
        raise
