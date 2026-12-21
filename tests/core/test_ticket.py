# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from jml_mcp.core.entities.ticket import Ticket

CREATED = datetime(2026, 12, 11, 8, 30, tzinfo=UTC)


def _ticket(**overrides: object) -> Ticket:
    fields: dict[str, object] = {
        "issue_key": "HR-1",
        "summary": "New joiner",
        "description": "Please create an account.",
        "status": "Open",
        "reporter_id": "acc-keller",
        "created": CREATED,
    }
    return Ticket.model_validate(fields | overrides)


def test_a_ticket_keeps_its_fields() -> None:
    ticket = _ticket()
    assert (ticket.issue_key, ticket.status, ticket.reporter_id) == ("HR-1", "Open", "acc-keller")


def test_a_ticket_is_immutable() -> None:
    with pytest.raises(ValidationError):
        _ticket().status = "Approved"  # type: ignore[misc]


@pytest.mark.parametrize("field", ["issue_key", "status", "reporter_id"])
def test_identity_fields_cannot_be_empty(field: str) -> None:
    with pytest.raises(ValidationError):
        _ticket(**{field: ""})


BAD_KEYS = [
    "hr-1",
    "HR-0",
    "HR-01",
    "HR-1 ",
    " HR-1",
    "HR/1",
    "../HR-1",
    "HR-1\n",
    "H-1",
    "HR-1234567890",
]


@pytest.mark.parametrize("key", ["HR-1", "JML-100", "IT2-42"])
def test_a_jira_style_key_is_accepted(key: str) -> None:
    assert _ticket(issue_key=key).issue_key == key


@pytest.mark.parametrize("key", BAD_KEYS)
def test_a_key_that_is_not_jira_style_is_rejected(key: str) -> None:
    with pytest.raises(ValidationError, match="issue key"):
        _ticket(issue_key=key)


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        _ticket(approved=True)


def test_text_fields_may_be_empty() -> None:
    ticket = _ticket(summary="", description="")
    assert ticket.summary == "" and ticket.description == ""
