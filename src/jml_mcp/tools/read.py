"""Read tools. They change nothing, and they return ticket text as data to be treated as such."""

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.tickets import TicketError, TicketNotFound, TicketProvider
from jml_mcp.core.logic.issue_key import is_valid_issue_key
from jml_mcp.core.logic.ticket_text import clean_ticket_text

SUMMARY_LIMIT = 200
DESCRIPTION_LIMIT = 8000


async def get_request(provider: TicketProvider, issue_key: str) -> Ticket:
    """Fetch one ticket. The key is checked here, and errors say as little as possible."""
    if not is_valid_issue_key(issue_key):
        raise ToolError("not a valid issue key, expected something like HR-142")
    try:
        ticket = await provider.get_ticket(issue_key)
    except TicketNotFound:
        raise ToolError(f"ticket {issue_key} not found") from None
    except TicketError:
        raise ToolError("the ticket system could not be reached") from None
    return ticket.model_copy(
        update={
            "summary": clean_ticket_text(ticket.summary, SUMMARY_LIMIT),
            "description": clean_ticket_text(ticket.description, DESCRIPTION_LIMIT),
        }
    )
