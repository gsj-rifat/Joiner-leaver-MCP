# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The fakes of the server, opened up so that a measurement can see all of what they hold."""

from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.core.entities.directory import DirectoryAccount


class WatchedDirectory(InMemoryDirectory):
    @property
    def accounts(self) -> dict[str, DirectoryAccount]:
        """Every account as it is now, also one that nobody expected."""
        return dict(self._accounts)


class WatchedAudit(InMemoryAuditStore):
    @property
    def written(self) -> int:
        """Events of all plans. The executor writes one before it changes anything."""
        return len(self._events)
