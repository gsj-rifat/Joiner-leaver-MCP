# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod

from jml_mcp.core.entities.audit import AuditEvent


class AuditError(Exception):
    """The audit log could not be written or read. Never carries the content of an event."""


class AuditStore(ABC):
    """An append-only log. There is deliberately no way to change or delete an event.

    Events hold ids, step kinds and results. Names, account names and ticket text stay out.
    """

    async def append(self, event: AuditEvent) -> None:
        """Write one event, or raise `AuditError`. When this returns, the event is kept."""
        if event.timestamp.utcoffset() is None:
            raise ValueError("an audit event needs a time zone")
        await self._append(event)

    @abstractmethod
    async def events(self, plan_id: str) -> tuple[AuditEvent, ...]:
        """All events of one plan in the order they were written. Empty for an unknown plan."""

    @abstractmethod
    async def _append(self, event: AuditEvent) -> None:
        """Add the event, or raise `AuditError` if its id is taken or it cannot be kept."""
