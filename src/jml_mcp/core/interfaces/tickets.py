# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod

from jml_mcp.core.entities.plan import StoredPlan
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.entities.trail import TicketTrail
from jml_mcp.core.logic.issue_key import is_valid_issue_key


class TicketError(Exception):
    """The ticket system could not answer. Never carries ticket text or credentials."""


class TicketNotFound(TicketError):
    """No ticket with this key exists, or the caller may not see it."""


class TicketProvider(ABC):
    """Read access to the ticket system, which is the request, approval and audit trail.

    `get_ticket` checks the key before anything else, so no implementation can build a URL or a
    query from a key that was not checked. Implementations only provide `_fetch_ticket`.
    """

    async def get_ticket(self, issue_key: str) -> Ticket:
        """Return the ticket, or raise `TicketNotFound` or `TicketError`."""
        if not is_valid_issue_key(issue_key):
            raise TicketNotFound("not a valid issue key")
        return await self._fetch_ticket(issue_key)

    @abstractmethod
    async def _fetch_ticket(self, issue_key: str) -> Ticket:
        """Fetch a ticket by a key that is known to be well formed."""


class ApprovalTrail(ABC):
    """Shows plans on tickets, and reads back what decides about an approval.

    It has no way to change a status, so nothing built on it can approve. As above, the key is
    checked here and an implementation only provides the methods with an underscore.
    """

    async def post_plan(self, stored: StoredPlan, text: str) -> None:
        """Show the plan on its own ticket. The key comes from the plan, never from a caller."""
        plan = stored.plan
        if not is_valid_issue_key(plan.issue_key):
            raise TicketNotFound("not a valid issue key")
        await self._add_plan(plan.issue_key, plan.plan_id, stored.plan_hash, text)

    async def post_note(self, issue_key: str, marker: str, text: str) -> bool:
        """Add a comment that is no plan. If it is already the newest thing this server wrote on
        the ticket, add nothing. Returns whether it was added. Two callers at the same moment can
        still both add it."""
        trail = await self.get_trail(issue_key)
        times = [post.at for post in trail.plan_posts] + [note.at for note in trail.notes]
        latest = max(times, default=None)
        if any(note.at == latest and note.marker == marker for note in trail.notes):
            return False
        await self._add_note(issue_key, marker, text)
        return True

    async def get_trail(self, issue_key: str) -> TicketTrail:
        """Return the whole trail, or raise. A cut-off one could hide that an approval ended."""
        if not is_valid_issue_key(issue_key):
            raise TicketNotFound("not a valid issue key")
        return await self._fetch_trail(issue_key)

    @abstractmethod
    async def _add_plan(self, issue_key: str, plan_id: str, plan_hash: str, text: str) -> None:
        """Add the text to the ticket so that `_fetch_trail` finds the plan again."""

    @abstractmethod
    async def _add_note(self, issue_key: str, marker: str, text: str) -> None:
        """Add the text to the ticket so that `_fetch_trail` finds the marker again."""

    @abstractmethod
    async def _fetch_trail(self, issue_key: str) -> TicketTrail:
        """Only plans and notes that the server's own account posted, unedited, may be returned. A
        comment by anyone else that looks like a plan is not one."""


class TicketSystem(TicketProvider, ApprovalTrail):
    """Both sides in one, because one system holds the tickets and their history."""
