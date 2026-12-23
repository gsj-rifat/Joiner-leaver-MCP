# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The database file: one server at a time, and never a guess about a file it does not know."""

import sqlite3
from pathlib import Path

import pytest

from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.core.logic.settings_builder import ConfigError


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "jml.db"


def test_a_new_file_is_created_and_can_be_opened_again(path: Path) -> None:
    for _ in range(2):
        Database(path).close()
    assert path.exists()


def test_a_second_server_on_the_same_file_is_refused_until_the_first_is_gone(path: Path) -> None:
    Database(path).close()
    first = Database(path)
    with pytest.raises(ConfigError, match="another server"):
        Database(path)
    first.close()
    Database(path).close()


def _sqlite_file(path: Path, *statements: str) -> None:
    connection = sqlite3.connect(path, autocommit=True)
    for statement in statements:
        connection.execute(statement)
    connection.close()


def test_a_database_of_another_program_is_refused_and_left_alone(path: Path) -> None:
    _sqlite_file(path, "CREATE TABLE holidays(day TEXT)", "INSERT INTO holidays VALUES('x')")
    before = path.read_bytes()
    with pytest.raises(ConfigError, match="not a jml-mcp database"):
        Database(path)
    assert path.read_bytes() == before


def test_a_file_of_a_newer_version_is_refused(path: Path) -> None:
    Database(path).close()
    _sqlite_file(path, "PRAGMA user_version = 99")
    with pytest.raises(ConfigError, match="version"):
        Database(path)


@pytest.mark.parametrize(
    "change",
    [
        "DROP TABLE steps",
        "ALTER TABLE plans DROP COLUMN content",
        "DROP TRIGGER audit_no_delete",
        "CREATE TABLE extra(x TEXT)",
    ],
)
def test_the_right_version_with_the_wrong_tables_is_refused_at_open(
    path: Path, change: str
) -> None:
    """The version number alone proves nothing. A missing trigger would open up the audit log."""
    Database(path).close()
    _sqlite_file(path, change)
    before = path.read_bytes()
    with pytest.raises(ConfigError, match="tables"):
        Database(path)
    assert path.read_bytes() == before


def test_a_damaged_page_is_found_at_open_and_not_at_the_first_read(path: Path) -> None:
    """The header and the table list are fine here, only the audit rows are overwritten."""
    Database(path).close()
    connection = sqlite3.connect(path, autocommit=True)
    query = "SELECT rootpage FROM sqlite_schema WHERE name = 'audit'"
    (page,) = connection.execute(query).fetchone()
    (size,) = connection.execute("PRAGMA page_size").fetchone()
    connection.close()
    content = bytearray(path.read_bytes())
    content[(page - 1) * size : page * size] = b"\xa5" * size
    path.write_bytes(content)
    with pytest.raises(ConfigError, match="damaged"):
        Database(path)
    assert path.read_bytes() == bytes(content)


def test_a_file_that_is_no_database_is_refused_and_left_alone(path: Path) -> None:
    path.write_text("shopping list " * 100, encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(ConfigError, match="cannot be used"):
        Database(path)
    assert path.read_bytes() == before


@pytest.mark.parametrize("part", ["missing/jml.db", "."])
def test_a_path_that_cannot_be_a_file_is_refused(tmp_path: Path, part: str) -> None:
    with pytest.raises(ConfigError, match="DATABASE_PATH"):
        Database(tmp_path / part)
    assert not (tmp_path / "missing").exists()


def test_a_refused_file_is_not_kept_locked(path: Path) -> None:
    _sqlite_file(path, "CREATE TABLE holidays(day TEXT)")
    with pytest.raises(ConfigError):
        Database(path)
    _sqlite_file(path, "INSERT INTO holidays VALUES('x')")


def test_work_that_fails_halfway_leaves_nothing_behind(path: Path) -> None:
    database = Database(path)

    def half(connection: sqlite3.Connection) -> None:
        connection.execute("INSERT INTO plans VALUES('p', 'h', '{}')")
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        database.run_now(half)
    count = database.run_now(lambda c: c.execute("SELECT count(*) FROM plans").fetchone()[0])
    assert count == 0


def test_every_write_is_synced_as_strictly_as_sqlite_can(path: Path) -> None:
    """EXTRA is 3. The lower levels are not promised to survive a power cut."""
    row = Database(path).run_now(lambda c: c.execute("PRAGMA synchronous").fetchone())
    assert row == (3,)
