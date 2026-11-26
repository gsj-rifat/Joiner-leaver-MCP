from abc import ABC, abstractmethod

from jml_mcp.core.entities.ticket import Ticket


class TicketError(Exception):
    """The ticket system could not answer. Never carries ticket text or credentials."""


class TicketNotFound(TicketError):
    """No ticket with this key exists, or the caller may not see it."""


class TicketProvider(ABC):
    """Read access to the ticket system, which is the request, approval and audit trail.

    Callers pass a key that `is_valid_issue_key` accepted. Implementations still must not
    build a URL or a query from the key without checking it again.
    """

    @abstractmethod
    async def get_ticket(self, issue_key: str) -> Ticket:
        """Return the ticket, or raise `TicketNotFound` or `TicketError`."""
