# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""ADR-013: a joiner is planned from complete fields and a free account name, or not at all."""

from datetime import date

import pytest

from jml_mcp.core.entities.config import Role, RoleMatrix
from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.entities.subject import Joiner, QuestionCode
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.logic.joiner_rules import resolve_joiner

from ...factories import DOMAIN

Q = QuestionCode
MATRIX = RoleMatrix(
    company="Test",
    roles={
        "sales": Role(names={}, aliases=("vertrieb",), groups=("GRP-Sales",), license="SKU-A"),
        "contractor": Role(
            names={}, aliases=(), groups=("GRP-Ext",), license="SKU-B", requires_end_date=True
        ),
    },
)
GOOD: dict[str, object] = {
    "request_type": "joiner",
    "person_name": "Jörg  Muster",
    "role": "sales",
    "start_date": "2027-02-01",
}


def _resolve(
    existing: DirectoryAccount | None = None, **changes: object
) -> Joiner | tuple[QuestionCode, ...]:
    result = resolve_joiner(TicketFields.model_validate(GOOD | changes), MATRIX, DOMAIN, existing)
    return result if isinstance(result, Joiner) else tuple(question.code for question in result)


def test_complete_fields_and_a_free_name_give_the_person_to_plan_for() -> None:
    assert _resolve() == Joiner(
        display_name="Jörg Muster",
        upn=f"joerg.muster@{DOMAIN}",
        role="sales",
        start_date=date(2027, 2, 1),
    )


def test_a_decomposed_umlaut_becomes_the_usual_single_letter() -> None:
    """Both look the same to an approver, so they must also give the same plan hash."""
    joiner = _resolve(person_name="Jo\u0308rg Muster")
    assert isinstance(joiner, Joiner) and joiner.display_name == "Jörg Muster"


def test_an_existing_account_is_never_planned_for() -> None:
    """`create_user` would answer ALREADY_DONE, and the groups would go to the wrong person."""
    taken = DirectoryAccount(upn=f"joerg.muster@{DOMAIN}", display_name="Jörg Muster")
    assert _resolve(existing=taken) == (Q.ACCOUNT_EXISTS,)
    assert _resolve(existing=taken.model_copy(update={"enabled": False})) == (Q.ACCOUNT_EXISTS,)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"request_type": None}, Q.REQUEST_TYPE),
        ({"request_type": "leaver"}, Q.REQUEST_TYPE),
        ({"person_name": None}, Q.NAME_MISSING),
        ({"person_name": "Jörg"}, Q.NAME_UNUSABLE),
        ({"person_name": "Paweł Nowak"}, Q.NAME_UNUSABLE),
        ({"role": None}, Q.ROLE_MISSING),
        ({"role": "marketing"}, Q.ROLE_UNKNOWN),
        ({"role": "Sales"}, Q.ROLE_UNKNOWN),
        ({"role": "vertrieb"}, Q.ROLE_UNKNOWN),
        ({"start_date": None}, Q.START_DATE_MISSING),
        ({"role": "contractor"}, Q.END_DATE_MISSING),
        ({"end_date": "2027-01-31"}, Q.DATES_REVERSED),
    ],
)
def test_one_problem_gives_exactly_one_question(
    changes: dict[str, object], expected: QuestionCode
) -> None:
    assert _resolve(**changes) == (expected,)


def test_a_contractor_with_an_end_date_is_planned() -> None:
    joiner = _resolve(role="contractor", end_date="2027-06-30")
    assert isinstance(joiner, Joiner) and joiner.end_date == date(2027, 6, 30)


def test_all_questions_come_at_once_so_the_requester_is_asked_once() -> None:
    result = resolve_joiner(TicketFields(), MATRIX, DOMAIN, None)
    assert not isinstance(result, Joiner)
    assert [question.code for question in result] == [
        Q.REQUEST_TYPE,
        Q.NAME_MISSING,
        Q.ROLE_MISSING,
        Q.START_DATE_MISSING,
    ]
