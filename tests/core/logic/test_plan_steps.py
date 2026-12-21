# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The steps of a plan come from the role matrix or the account, in an order that is safe."""

from datetime import date

import pytest

from jml_mcp.core.entities.config import Role
from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.entities.plan import Step, StepKind
from jml_mcp.core.entities.subject import Joiner, Leaver, Removals
from jml_mcp.core.logic.plan_steps import joiner_steps, leaver_steps

from ...factories import USER

K = StepKind
SALES = Role(
    names={}, aliases=(), groups=("GRP-Staff", "GRP-Sales"), license="SKU-A", hardware=("laptop",)
)
CONTRACTOR = SALES.model_copy(update={"groups": ("GRP-Ext",), "hardware": ()})
JOINER = Joiner(display_name="Max Muster", upn=USER, role="sales", start_date=date(2027, 2, 1))
LEAVER = Leaver(
    account=DirectoryAccount(upn=USER, display_name="Max Muster"), last_day=date(2027, 1, 31)
)
REMOVALS = Removals(
    groups=("GRP-Sales", "GRP-Staff"), licenses=("SKU-A",), blocked_groups=("GRP-IT-Admins",)
)


def _what(steps: tuple[Step, ...]) -> list[tuple[StepKind, str, dict[str, str]]]:
    return [(step.kind, step.target, dict(step.params)) for step in steps]


def _needs(steps: tuple[Step, ...]) -> dict[StepKind, set[StepKind]]:
    kind = {step.id: step.kind for step in steps}
    return {step.kind: {kind[needed] for needed in step.depends_on} for step in steps}


def test_a_joiner_gets_the_row_of_the_role_and_nothing_else() -> None:
    assert _what(joiner_steps(JOINER, SALES, "DE", "HR-1")) == [
        (K.CREATE_USER, USER, {"display_name": "Max Muster"}),
        (K.SET_USAGE_LOCATION, USER, {"location": "DE"}),
        (K.ADD_GROUP, USER, {"group": "GRP-Staff"}),
        (K.ADD_GROUP, USER, {"group": "GRP-Sales"}),
        (K.ASSIGN_LICENSE, USER, {"sku": "SKU-A"}),
        (K.CREATE_SUBTASK, "HR-1", {"topic": "hardware"}),
    ]


def test_a_role_without_hardware_gets_no_hardware_sub_task() -> None:
    steps = joiner_steps(JOINER, CONTRACTOR, "DE", "HR-1")
    assert K.CREATE_SUBTASK not in {step.kind for step in steps}


def test_a_joiner_gets_nothing_before_the_account_was_created() -> None:
    needs = _needs(joiner_steps(JOINER, SALES, "DE", "HR-1"))
    assert needs[K.CREATE_USER] == set() and needs[K.CREATE_SUBTASK] == set()
    assert needs[K.SET_USAGE_LOCATION] == needs[K.ADD_GROUP] == {K.CREATE_USER}
    assert needs[K.ASSIGN_LICENSE] == {K.SET_USAGE_LOCATION}


def test_a_leaver_loses_what_the_account_holds_and_policy_lets_go() -> None:
    assert _what(leaver_steps(LEAVER, REMOVALS, SALES, "HR-1")) == [
        (K.DISABLE_USER, USER, {}),
        (K.REVOKE_SESSIONS, USER, {}),
        (K.REMOVE_GROUP, USER, {"group": "GRP-Sales"}),
        (K.REMOVE_GROUP, USER, {"group": "GRP-Staff"}),
        (K.REMOVE_LICENSE, USER, {"sku": "SKU-A"}),
        (K.CREATE_SUBTASK, "HR-1", {"topic": "device_return"}),
        (K.CREATE_SUBTASK, "HR-1", {"topic": "mailbox_handover"}),
    ]


def test_a_leaver_is_disabled_before_anything_else_is_taken_away() -> None:
    """Sessions revoked first would simply be opened again by the next sign-in."""
    needs = _needs(leaver_steps(LEAVER, REMOVALS, SALES, "HR-1"))
    for kind in (K.REVOKE_SESSIONS, K.REMOVE_GROUP, K.REMOVE_LICENSE):
        assert needs[kind] == {K.DISABLE_USER}, kind
    assert needs[K.DISABLE_USER] == needs[K.CREATE_SUBTASK] == set()


@pytest.mark.parametrize(("role", "asked"), [(CONTRACTOR, False), (SALES, True), (None, True)])
def test_devices_are_asked_for_unless_the_role_is_known_to_have_none(
    role: Role | None, asked: bool
) -> None:
    topics = [s.params.get("topic") for s in leaver_steps(LEAVER, REMOVALS, role, "HR-1")]
    assert ("device_return" in topics) is asked


def test_an_account_that_holds_nothing_is_still_disabled() -> None:
    kinds = [step.kind for step in leaver_steps(LEAVER, Removals(), None, "HR-1")]
    assert kinds == [K.DISABLE_USER, K.REVOKE_SESSIONS, K.CREATE_SUBTASK, K.CREATE_SUBTASK]
