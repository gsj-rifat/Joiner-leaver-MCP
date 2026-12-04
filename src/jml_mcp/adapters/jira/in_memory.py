from collections.abc import Iterable

from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.tickets import TicketNotFound, TicketProvider


class InMemoryTicketProvider(TicketProvider):
    """A fake ticket system for tests, demos and local runs. It holds fixed synthetic tickets."""

    def __init__(self, tickets: Iterable[Ticket]) -> None:
        self._tickets = {ticket.issue_key: ticket for ticket in tickets}

    async def _fetch_ticket(self, issue_key: str) -> Ticket:
        try:
            return self._tickets[issue_key]
        except KeyError:
            raise TicketNotFound(f"no ticket {issue_key}") from None
