# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Every field of the request form counts, also one that is added later."""

import pytest

from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.logic.form_hash import form_hash

FULL = {
    "request_type": "leaver",
    "person_name": "Jörg Muster",
    "role": "sales",
    "start_date": "2026-01-01",
    "end_date": "2027-01-31",
    "upn": "joerg.muster@test.example.com",
}


def test_the_example_fills_every_field() -> None:
    assert set(FULL) == set(TicketFields.model_fields)


def test_the_same_form_has_the_same_hash() -> None:
    first, second = (form_hash(TicketFields.model_validate(FULL)) for _ in range(2))
    assert first == second and len(first) == 64


@pytest.mark.parametrize("field", list(FULL))
def test_clearing_any_field_changes_the_hash(field: str) -> None:
    cleared = TicketFields.model_validate(FULL | {field: None})
    assert form_hash(cleared) != form_hash(TicketFields.model_validate(FULL))


def test_a_blank_field_is_the_same_as_a_missing_one() -> None:
    assert form_hash(TicketFields(role=" ")) == form_hash(TicketFields())
