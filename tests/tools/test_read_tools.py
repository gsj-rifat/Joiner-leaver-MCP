# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import UTC, datetime

import pytest
from fastmcp.exceptions import ToolError

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.core.entities.ticket import Ticket, TicketFields
from jml_mcp.core.interfaces.tickets import TicketError, TicketProvider
from jml_mcp.tools.read import DESCRIPTION_LIMIT, FIELD_LIMIT, SUMMARY_LIMIT, get_request


def _ticket(**overrides: object) -> Ticket:
    fields: dict[str, object] = {
        "issue_key": "HR-1",
        "summary": "New joiner",
        "description": "Please create an account.",
        "status": "Open",
        "reporter_id": "acc-keller",
        "created": datetime(2026, 12, 11, tzinfo=UTC),
    }
    return Ticket.model_validate(fields | overrides)


class _BrokenProvider(TicketProvider):
    async def _fetch_ticket(self, issue_key: str) -> Ticket:
        raise TicketError("connection to https://secret.example failed with token abc")


async def test_a_ticket_is_returned_with_its_fields() -> None:
    result = await get_request(InMemoryTicketProvider([_ticket()]), "HR-1")
    assert (result.issue_key, result.status, result.reporter_id) == ("HR-1", "Open", "acc-keller")


async def test_text_is_cleaned_and_capped() -> None:
    long_text = "x" * (DESCRIPTION_LIMIT + 50)
    ticket = _ticket(summary="hi\u200b" + "y" * SUMMARY_LIMIT, description=long_text)
    result = await get_request(InMemoryTicketProvider([ticket]), "HR-1")
    assert "\u200b" not in result.summary
    assert len(result.summary) == SUMMARY_LIMIT
    assert len(result.description) == DESCRIPTION_LIMIT


@pytest.mark.parametrize("key", ["", "hr-1", "HR-1/../x", "HR-1 ", "http://evil.example/HR-1"])
async def test_a_malformed_key_is_refused_before_the_provider_is_asked(key: str) -> None:
    provider = _BrokenProvider()
    with pytest.raises(ToolError, match="issue key"):
        await get_request(provider, key)


async def test_an_unknown_ticket_gives_a_short_error() -> None:
    with pytest.raises(ToolError, match="not found"):
        await get_request(InMemoryTicketProvider([]), "HR-9")


async def test_provider_errors_do_not_leak_their_details() -> None:
    with pytest.raises(ToolError) as raised:
        await get_request(_BrokenProvider(), "HR-1")
    message = str(raised.value)
    assert "secret.example" not in message and "token" not in message


async def test_the_request_fields_are_returned() -> None:
    fields = {"request_type": "joiner", "person_name": "Jörg Muster", "start_date": "2027-02-01"}
    result = await get_request(InMemoryTicketProvider([_ticket(fields=fields)]), "HR-1")
    assert result.fields == TicketFields.model_validate(fields)


@pytest.mark.parametrize("name", ["person_name", "role", "upn"])
async def test_text_fields_are_cleaned_put_on_one_line_and_capped(name: str) -> None:
    dirty = "Max\u200b\nMuster\u202e " + "y" * FIELD_LIMIT
    ticket = _ticket(fields={name: dirty})
    value = getattr((await get_request(InMemoryTicketProvider([ticket]), "HR-1")).fields, name)
    assert value.startswith("Max Muster y")
    assert "\n" not in value and len(value) <= FIELD_LIMIT


async def test_a_field_of_only_invisible_characters_reads_as_missing() -> None:
    ticket = _ticket(fields={"role": "\u200b\u200b"})
    result = await get_request(InMemoryTicketProvider([ticket]), "HR-1")
    assert result.fields.role is None
