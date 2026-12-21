# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod

from jml_mcp.core.entities.directory import ChangeResult
from jml_mcp.core.interfaces.tickets import TicketNotFound
from jml_mcp.core.logic.issue_key import is_valid_issue_key


def _require_key(issue_key: str) -> None:
    if not is_valid_issue_key(issue_key):
        raise TicketNotFound("not a valid issue key")


class SubtaskReader(ABC):
    """Shows which follow-up work a ticket already has. The key is checked before any lookup."""

    async def topics(self, issue_key: str) -> frozenset[str]:
        """The topics of the sub-tasks this server created. Raises `TicketNotFound`."""
        _require_key(issue_key)
        return await self._fetch_topics(issue_key)

    @abstractmethod
    async def _fetch_topics(self, issue_key: str) -> frozenset[str]: ...


class SubtaskWriter(ABC):
    """Creates follow-up work for people. A ticket gets one sub-task per topic, so a retry or a
    second plan for the same ticket answers ALREADY_DONE. Which topics exist is the policy
    engine's question."""

    async def create_subtask(self, issue_key: str, topic: str) -> ChangeResult:
        """Create the sub-task under its ticket. Raises `TicketNotFound` or `TicketError`."""
        _require_key(issue_key)
        return await self._create_subtask(issue_key, topic)

    @abstractmethod
    async def _create_subtask(self, issue_key: str, topic: str) -> ChangeResult: ...


class SubtaskProvider(SubtaskReader, SubtaskWriter):
    """A ticket system that can read and create sub-tasks."""
