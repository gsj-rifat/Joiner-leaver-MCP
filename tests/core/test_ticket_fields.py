# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The request fields a requester fills in. What is missing stays visibly missing (ADR-013)."""

from datetime import date

import pytest
from pydantic import ValidationError

from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.ticket import Ticket, TicketFields

TEXT_FIELDS = ["person_name", "role", "upn"]


def test_fields_keep_what_was_filled_in() -> None:
    fields = TicketFields.model_validate(
        {
            "request_type": "leaver",
            "person_name": "Max Muster",
            "role": "sales",
            "end_date": "2027-01-31",
            "upn": "max.muster@test.example.com",
        }
    )
    assert fields.request_type is RequestType.LEAVER
    assert (fields.person_name, fields.role) == ("Max Muster", "sales")
    assert (fields.start_date, fields.end_date) == (None, date(2027, 1, 31))
    assert fields.upn == "max.muster@test.example.com"


def test_a_ticket_without_fields_has_every_field_missing() -> None:
    ticket = Ticket.model_validate(
        {
            "issue_key": "HR-1",
            "summary": "Joiner: Max Muster, sales",
            "description": "",
            "status": "Open",
            "reporter_id": "acc-keller",
            "created": "2026-12-11T08:00:00+00:00",
        }
    )
    assert set(ticket.fields.model_dump().values()) == {None}


@pytest.mark.parametrize("name", TEXT_FIELDS)
@pytest.mark.parametrize("blank", ["", " ", "\t\n"])
def test_a_blank_field_counts_as_missing(name: str, blank: str) -> None:
    assert getattr(TicketFields.model_validate({name: blank}), name) is None


@pytest.mark.parametrize("name", TEXT_FIELDS)
def test_a_value_is_kept_exactly_so_the_later_checks_see_what_was_typed(name: str) -> None:
    assert getattr(TicketFields.model_validate({name: " Sales "}), name) == " Sales "


def test_an_unknown_role_still_loads_because_the_rules_answer_it_not_the_loader() -> None:
    assert TicketFields(role="marketing").role == "marketing"


@pytest.mark.parametrize("bad", [{"request_type": "mover"}, {"start_date": "soon"}, {"admin": "x"}])
def test_a_value_the_form_could_not_hold_is_rejected(bad: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        TicketFields.model_validate(bad)


def test_fields_are_immutable() -> None:
    with pytest.raises(ValidationError):
        TicketFields().role = "management"  # type: ignore[misc]
