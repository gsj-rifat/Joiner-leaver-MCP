# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.audit import AuditEvent
from jml_mcp.core.interfaces.audit import AuditError, AuditStore


class InMemoryAuditStore(AuditStore):
    """Keeps events in memory for tests, demos and local runs. A restart loses all of them."""

    def __init__(self) -> None:
        self._events: dict[str, AuditEvent] = {}

    async def _append(self, event: AuditEvent) -> None:
        if event.event_id in self._events:
            raise AuditError("an event with this id is already written")
        self._events[event.event_id] = event

    async def events(self, plan_id: str) -> tuple[AuditEvent, ...]:
        return tuple(event for event in self._events.values() if event.plan_id == plan_id)
