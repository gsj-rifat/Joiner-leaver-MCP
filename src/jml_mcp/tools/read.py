# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Read tools. They change nothing, and they return text people wrote as data, never as orders."""

from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.directory import UserCheck
from jml_mcp.core.entities.runbook import RunbookAnswer
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.directory import DirectoryReader
from jml_mcp.core.interfaces.retriever import Retriever
from jml_mcp.core.interfaces.tickets import TicketProvider
from jml_mcp.core.logic.issue_key import is_valid_issue_key
from jml_mcp.core.logic.ticket_text import clean_ticket_text, one_line
from jml_mcp.tools.errors import provider_errors, search_errors

SUMMARY_LIMIT = 200
DESCRIPTION_LIMIT = 8000
DISPLAY_NAME_LIMIT = 200
FIELD_LIMIT = 200
_TEXT_FIELDS = ("person_name", "role", "upn")


def checked_key(issue_key: str) -> str:
    if not is_valid_issue_key(issue_key):
        raise ToolError("not a valid issue key, expected something like HR-142")
    return issue_key


async def get_request(provider: TicketProvider, issue_key: str) -> Ticket:
    """Fetch one ticket. The key is checked here, and errors say as little as possible."""
    with provider_errors():
        ticket = await provider.get_ticket(checked_key(issue_key))
    return ticket.model_copy(
        update={
            "summary": clean_ticket_text(ticket.summary, SUMMARY_LIMIT),
            "description": clean_ticket_text(ticket.description, DESCRIPTION_LIMIT),
            "fields": ticket.fields.model_copy(
                update={
                    name: one_line(getattr(ticket.fields, name) or "", FIELD_LIMIT) or None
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
    with provider_errors():
        account = await reader.get_account(upn)
    if account is None:
        return UserCheck(account=None)
    name = one_line(account.display_name, DISPLAY_NAME_LIMIT)
    return UserCheck(account=account.model_copy(update={"display_name": name}))


async def search_runbook(retriever: Retriever, query: str, k: int) -> RunbookAnswer:
    """Passages that explain a rule. The rules themselves are applied by the plan tools."""
    with search_errors():
        return RunbookAnswer(passages=await retriever.search(query, k))
