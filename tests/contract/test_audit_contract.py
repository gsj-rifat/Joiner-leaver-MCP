# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every AuditStore must show. Add a new implementation to AUDIT_FACTORIES."""

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.adapters.store.sqlite_audit import SqliteAuditStore
from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.interfaces.audit import AuditError, AuditStore

AuditFactory = Callable[[Path], AuditStore]


def in_memory(folder: Path) -> AuditStore:
    return InMemoryAuditStore()


def sqlite(folder: Path) -> AuditStore:
    return SqliteAuditStore(Database(folder / "audit.db"))


AUDIT_FACTORIES: list[AuditFactory] = [in_memory, sqlite]
NOON = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)


@pytest.fixture(params=AUDIT_FACTORIES, ids=lambda factory: factory.__name__)
def audit(request: pytest.FixtureRequest, tmp_path: Path) -> AuditStore:
    factory: AuditFactory = request.param
    return factory(tmp_path)


def _event(event_id: str = "e1", **overrides: Any) -> AuditEvent:
    fields: dict[str, Any] = {
        "event_id": event_id,
        "plan_id": "plan-1",
        "step_id": "s1",
        "timestamp": NOON,
        "actor": "jml-mcp",
        "action": "execute_step",
        "outcome": AuditOutcome.ALLOWED,
        "details": {"kind": "create_user"},
    }
    return AuditEvent(**(fields | overrides))


async def test_events_come_back_whole_and_in_the_order_they_were_written(
    audit: AuditStore,
) -> None:
    """The order written counts, not the clock, which can be set back."""
    events = (_event("e2"), _event("e1", timestamp=NOON.replace(hour=9)), _event("e3"))
    for event in events:
        await audit.append(event)
    assert await audit.events("plan-1") == events


async def test_plans_are_kept_apart_and_an_unknown_one_has_no_events(audit: AuditStore) -> None:
    await audit.append(_event("e1"))
    await audit.append(_event("e2", plan_id="plan-2"))
    assert [event.event_id for event in await audit.events("plan-2")] == ["e2"]
    for unknown in ("plan-9", "\ud800"):
        assert await audit.events(unknown) == ()


async def test_a_written_event_can_never_be_replaced(audit: AuditStore) -> None:
    await audit.append(_event("e1"))
    for plan_id in ("plan-1", "plan-2"):
        with pytest.raises(AuditError):
            await audit.append(_event("e1", plan_id=plan_id, outcome=AuditOutcome.DENIED))
    assert await audit.events("plan-1") == (_event("e1"),)


async def test_a_time_without_a_zone_is_refused(audit: AuditStore) -> None:
    with pytest.raises(ValueError, match="time zone"):
        await audit.append(_event(timestamp=datetime(2026, 12, 24, 12, 0)))
    assert await audit.events("plan-1") == ()


def test_the_log_has_no_way_to_change_or_delete_an_event() -> None:
    public = {name for name in dir(AuditStore) if not name.startswith("_")}
    assert public == {"append", "events"}
