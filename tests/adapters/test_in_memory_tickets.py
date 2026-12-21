# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import UTC, datetime

import pytest

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.tickets import TicketError, TicketNotFound


def _ticket(key: str) -> Ticket:
    return Ticket(
        issue_key=key,
        summary=f"summary {key}",
        description="text",
        status="Open",
        reporter_id="acc-keller",
        created=datetime(2026, 12, 11, tzinfo=UTC),
    )


async def test_a_known_ticket_is_returned() -> None:
    provider = InMemoryTicketProvider([_ticket("HR-1"), _ticket("HR-2")])
    assert (await provider.get_ticket("HR-2")).summary == "summary HR-2"


async def test_an_unknown_ticket_raises_not_found() -> None:
    provider = InMemoryTicketProvider([_ticket("HR-1")])
    with pytest.raises(TicketNotFound):
        await provider.get_ticket("HR-9")


async def test_not_found_is_a_ticket_error_and_names_only_the_key() -> None:
    provider = InMemoryTicketProvider([])
    with pytest.raises(TicketError) as raised:
        await provider.get_ticket("HR-9")
    assert str(raised.value) == "no ticket HR-9"
