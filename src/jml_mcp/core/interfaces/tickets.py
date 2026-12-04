from abc import ABC, abstractmethod

from jml_mcp.core.entities.ticket import Ticket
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
