"""Read tools. They change nothing, and they return text people wrote as data, never as orders."""

import math

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.directory import UserCheck
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.directory import (
    DirectoryError,
    DirectoryReader,
    DirectoryThrottled,
    InvalidUpn,
)
from jml_mcp.core.interfaces.tickets import TicketError, TicketNotFound, TicketProvider
from jml_mcp.core.logic.issue_key import is_valid_issue_key
from jml_mcp.core.logic.ticket_text import clean_ticket_text

SUMMARY_LIMIT = 200
DESCRIPTION_LIMIT = 8000
DISPLAY_NAME_LIMIT = 200
FIELD_LIMIT = 200
_TEXT_FIELDS = ("person_name", "role", "upn")


def _one_line(text: str, limit: int) -> str:
    return " ".join(clean_ticket_text(text, limit).split())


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
            "fields": ticket.fields.model_copy(
                update={
                    name: _one_line(getattr(ticket.fields, name) or "", FIELD_LIMIT) or None
                    for name in _TEXT_FIELDS
                }
            ),
        }
    )


async def check_user(reader: DirectoryReader, upn: str) -> UserCheck:
    """Look up one user. The reader checks the UPN before it asks the directory.

    A failed lookup is always an error. Answering "does not exist" instead could make a planner
    create an account that is already there.
    """
    try:
        account = await reader.get_account(upn)
    except InvalidUpn:
        raise ToolError("not a valid UPN of the configured domain") from None
    except DirectoryThrottled as error:
        seconds = math.ceil(error.retry_after_seconds)
        raise ToolError(f"the directory is busy, try again in {seconds} seconds") from None
    except DirectoryError:
        raise ToolError("the directory could not be reached") from None
    if account is None:
        return UserCheck(account=None)
    name = _one_line(account.display_name, DISPLAY_NAME_LIMIT)
    return UserCheck(account=account.model_copy(update={"display_name": name}))
