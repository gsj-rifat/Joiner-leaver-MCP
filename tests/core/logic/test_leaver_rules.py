# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""ADR-013: a leaver is one certain account, or there is a question. Nobody is guessed."""

from datetime import date, time
from zoneinfo import ZoneInfo

import pytest

from jml_mcp.core.entities.config import Role, RoleMatrix
from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.entities.policy import PolicySettings, RoleGrant
from jml_mcp.core.entities.subject import Leaver, QuestionCode
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.logic.leaver_rules import leaver_removals, resolve_leaver

from ...factories import DOMAIN

Q = QuestionCode
STAFF = "GRP-Staff"


def _role(group: str) -> Role:
    return Role(names={}, aliases=(), groups=(STAFF, group), license="SKU-A")


MATRIX = RoleMatrix(
    company="Test", roles={"sales": _role("GRP-Sales"), "warehouse": _role("GRP-Warehouse")}
)


def _account(local: str, group: str = "GRP-Sales", **changes: object) -> DirectoryAccount:
    fields = {"upn": f"{local}@{DOMAIN}", "display_name": "Anna Muster", "groups": {STAFF, group}}
    return DirectoryAccount.model_validate(fields | changes)


ANNA, ANNA2 = _account("anna.muster"), _account("anna.muster2", "GRP-Warehouse")
GOOD: dict[str, object] = {
    "request_type": "leaver",
    "person_name": "Anna Muster",
    "end_date": "2027-01-31",
}


def _resolve(*matches: DirectoryAccount, **changes: object) -> Leaver | tuple[QuestionCode, ...]:
    result = resolve_leaver(TicketFields.model_validate(GOOD | changes), MATRIX, matches)
    return result if isinstance(result, Leaver) else tuple(question.code for question in result)


@pytest.mark.parametrize("role", [None, "sales"])
def test_one_match_whose_role_fits_or_is_not_given_is_the_leaver(role: str | None) -> None:
    assert _resolve(ANNA, role=role) == Leaver(account=ANNA, role=role, last_day=date(2027, 1, 31))


def test_namesakes_are_never_told_apart_by_the_role_alone() -> None:
    """The runbook asks in this case, even when the department would point to one of them."""
    assert _resolve(ANNA, ANNA2) == (Q.PERSON_AMBIGUOUS,)
    assert _resolve(ANNA, ANNA2, role="sales") == (Q.PERSON_AMBIGUOUS,)


def test_the_upn_settles_which_namesake_is_meant() -> None:
    leaver = _resolve(ANNA, ANNA2, upn=ANNA2.upn.upper())
    assert isinstance(leaver, Leaver) and leaver.account == ANNA2


@pytest.mark.parametrize("matches", [(ANNA,), (ANNA, ANNA2)])
def test_a_upn_that_does_not_belong_to_the_name_is_a_question(
    matches: tuple[DirectoryAccount, ...],
) -> None:
    """Even with one match: name and account contradict each other, so one of them is wrong."""
    assert _resolve(*matches, upn=f"stefan.vogel@{DOMAIN}") == (Q.UPN_MISMATCH,)


@pytest.mark.parametrize("upn", [None, ANNA.upn])
def test_a_name_nobody_has_is_a_question(upn: str | None) -> None:
    assert _resolve(upn=upn) == (Q.PERSON_NOT_FOUND,)


def test_a_role_the_account_does_not_have_is_a_question() -> None:
    assert _resolve(ANNA, role="warehouse") == (Q.ROLE_MISMATCH,)
    assert _resolve(ANNA, ANNA2, role="sales", upn=ANNA2.upn) == (Q.ROLE_MISMATCH,)


def test_sharing_only_the_staff_group_does_not_make_a_role_fit() -> None:
    assert _resolve(_account("anna.muster", STAFF), role="sales") == (Q.ROLE_MISMATCH,)


def test_extra_groups_do_not_stop_a_role_from_fitting() -> None:
    busy = ANNA.model_copy(update={"groups": ANNA.groups | {"GRP-Project"}})
    assert isinstance(_resolve(busy, role="sales"), Leaver)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"request_type": None}, Q.REQUEST_TYPE),
        ({"request_type": "joiner"}, Q.REQUEST_TYPE),
        ({"role": "marketing"}, Q.ROLE_UNKNOWN),
        ({"end_date": None}, Q.END_DATE_MISSING),
    ],
)
def test_one_problem_gives_exactly_one_question(
    changes: dict[str, object], expected: QuestionCode
) -> None:
    assert _resolve(ANNA, **changes) == (expected,)


def test_a_blank_name_is_asked_for_and_not_reported_as_unknown() -> None:
    assert _resolve(person_name=None, end_date=None) == (Q.NAME_MISSING, Q.END_DATE_MISSING)


def test_a_disabled_account_is_still_the_leaver() -> None:
    assert isinstance(_resolve(ANNA.model_copy(update={"enabled": False})), Leaver)


def test_removals_follow_the_account_and_name_what_policy_keeps_back() -> None:
    settings = PolicySettings(
        allowed_approvers=frozenset({"a"}),
        group_allowlist=frozenset({STAFF, "GRP-Sales", "GRP-Warehouse"}),
        upn_domain=DOMAIN,
        hold_period_days=30,
        time_zone=ZoneInfo("Europe/Berlin"),
        leaver_cutoff=time(18),
        role_grants={"sales": RoleGrant(groups=frozenset({"GRP-Sales"}), license="SKU-A")},
    )
    account = ANNA.model_copy(
        update={
            "groups": ANNA.groups | {"GRP-IT-Admins"},
            "licenses": frozenset({"SKU-Z", "SKU-A"}),
        }
    )
    removals = leaver_removals(account, settings)
    assert removals.groups == ("GRP-Sales", STAFF)
    assert removals.licenses == ("SKU-A",)
    assert removals.blocked_groups == ("GRP-IT-Admins",)
    assert removals.blocked_licenses == ("SKU-Z",)
