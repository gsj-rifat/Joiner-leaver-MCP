# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.directory import ChangeOutcome, ChangeResult
from jml_mcp.core.interfaces.subtasks import SubtaskProvider, SubtaskReader, SubtaskWriter
from jml_mcp.core.interfaces.tickets import TicketProvider

_IN_PLACE = ChangeResult(outcome=ChangeOutcome.ALREADY_DONE, detail="already in place")


class InMemorySubtasks(SubtaskProvider):
    """Fake sub-tasks under the tickets of a provider. State lives in memory only."""

    def __init__(self, tickets: TicketProvider) -> None:
        self._tickets = tickets
        self._topics: dict[str, frozenset[str]] = {}

    async def _fetch_topics(self, issue_key: str) -> frozenset[str]:
        await self._tickets.get_ticket(issue_key)
        return self._topics.get(issue_key, frozenset())

    async def _create_subtask(self, issue_key: str, topic: str) -> ChangeResult:
        await self._tickets.get_ticket(issue_key)
        # Nothing is awaited between the check and the write, so two calls cannot both create it.
        topics = self._topics.get(issue_key, frozenset())
        if topic in topics:
            return _IN_PLACE
        self._topics[issue_key] = topics | {topic}
        return ChangeResult(outcome=ChangeOutcome.APPLIED, detail="sub-task created")


class DryRunSubtasks(SubtaskWriter):
    """A writer that cannot write. It holds only a reader and never answers APPLIED."""

    def __init__(self, reader: SubtaskReader) -> None:
        self._reader = reader

    async def _create_subtask(self, issue_key: str, topic: str) -> ChangeResult:
        if topic in await self._reader.topics(issue_key):
            return _IN_PLACE
        return ChangeResult(outcome=ChangeOutcome.SIMULATED, detail="dry run: would create_subtask")
