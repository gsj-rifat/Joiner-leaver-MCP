# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every directory that really writes must show. Add a real provider to FACTORIES.

The dry-run wrapper is not in this list on purpose: it never changes anything, so it has
its own suite (tests/adapters/test_dry_run_directory.py).
"""

from collections.abc import Callable

import pytest

from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.core.entities.directory import ChangeOutcome, DirectoryAccount
from jml_mcp.core.interfaces.directory import DirectoryNotFound, DirectoryProvider, InvalidUpn

from ..factories import DOMAIN

ANNA = "anna.test@test.example.com"
BARE = "bare.user@test.example.com"
NEW = "new.person@test.example.com"
GHOST = "ghost.user@test.example.com"
APPLIED, DONE = ChangeOutcome.APPLIED, ChangeOutcome.ALREADY_DONE
ACCOUNTS = [
    DirectoryAccount(
        upn=ANNA,
        display_name="Anna Test",
        usage_location="DE",
        groups=frozenset({"GRP-A"}),
        licenses=frozenset({"SKU-A"}),
    ),
    DirectoryAccount(upn=BARE, display_name="Bare User"),
]
Factory = Callable[[list[DirectoryAccount]], DirectoryProvider]


def _in_memory(accounts: list[DirectoryAccount]) -> DirectoryProvider:
    return InMemoryDirectory(
        accounts,
        DOMAIN,
        groups={"GRP-A", "GRP-B"},
        licenses={"SKU-A", "SKU-B"},
    )


FACTORIES: list[Factory] = [_in_memory]


@pytest.fixture(params=FACTORIES, ids=lambda factory: factory.__name__)
def directory(request: pytest.FixtureRequest) -> DirectoryProvider:
    factory: Factory = request.param
    return factory(ACCOUNTS)


async def test_a_known_account_is_returned_and_an_unknown_one_is_none(
    directory: DirectoryProvider,
) -> None:
    account = await directory.get_account(ANNA)
    assert account is not None and account.display_name == "Anna Test"
    assert await directory.get_account(GHOST) is None


async def test_a_new_user_is_created_once_and_disabled(directory: DirectoryProvider) -> None:
    """The runbook keeps a joiner disabled until the start date. No call creates one enabled."""
    first = await directory.create_user(NEW, "New Person")
    again = await directory.create_user(NEW, "Someone Else")
    account = await directory.get_account(NEW)
    assert (first.outcome, again.outcome) == (APPLIED, DONE)
    assert account is not None and account.display_name == "New Person"
    assert not account.enabled and not account.groups and not account.licenses


async def test_creating_an_existing_user_changes_nothing(directory: DirectoryProvider) -> None:
    assert (await directory.create_user(ANNA, "Other Name")).outcome is DONE
    account = await directory.get_account(ANNA)
    assert account is not None and account.display_name == "Anna Test"


async def test_usage_location_is_set_once(directory: DirectoryProvider) -> None:
    assert (await directory.set_usage_location(BARE, "DE")).outcome is APPLIED
    assert (await directory.set_usage_location(BARE, "DE")).outcome is DONE
    account = await directory.get_account(BARE)
    assert account is not None and account.usage_location == "DE"


async def test_a_group_is_added_once_and_removed_once(directory: DirectoryProvider) -> None:
    assert (await directory.add_group(BARE, "GRP-B")).outcome is APPLIED
    assert (await directory.add_group(BARE, "GRP-B")).outcome is DONE
    account = await directory.get_account(BARE)
    assert account is not None and account.groups == {"GRP-B"}
    assert (await directory.remove_group(BARE, "GRP-B")).outcome is APPLIED
    assert (await directory.remove_group(BARE, "GRP-B")).outcome is DONE
    account = await directory.get_account(BARE)
    assert account is not None and not account.groups


async def test_a_licence_is_assigned_once_and_removed_once(directory: DirectoryProvider) -> None:
    assert (await directory.assign_license(ANNA, "SKU-B")).outcome is APPLIED
    assert (await directory.assign_license(ANNA, "SKU-B")).outcome is DONE
    assert (await directory.remove_license(ANNA, "SKU-B")).outcome is APPLIED
    assert (await directory.remove_license(ANNA, "SKU-B")).outcome is DONE
    account = await directory.get_account(ANNA)
    assert account is not None and account.licenses == {"SKU-A"}


async def test_disabling_keeps_the_account_and_what_it_holds(directory: DirectoryProvider) -> None:
    assert (await directory.disable_user(ANNA)).outcome is APPLIED
    assert (await directory.disable_user(ANNA)).outcome is DONE
    account = await directory.get_account(ANNA)
    assert account is not None and not account.enabled
    assert account.groups == {"GRP-A"} and account.licenses == {"SKU-A"}


async def test_revoking_sessions_is_applied_every_time(directory: DirectoryProvider) -> None:
    """The one write that is never ALREADY_DONE: a new sign-in can happen between two calls."""
    assert (await directory.revoke_sessions(ANNA)).outcome is APPLIED
    assert (await directory.revoke_sessions(ANNA)).outcome is APPLIED


async def test_every_change_to_an_unknown_user_is_not_found(directory: DirectoryProvider) -> None:
    calls = [
        directory.set_usage_location(GHOST, "DE"),
        directory.add_group(GHOST, "GRP-A"),
        directory.remove_group(GHOST, "GRP-A"),
        directory.assign_license(GHOST, "SKU-A"),
        directory.remove_license(GHOST, "SKU-A"),
        directory.disable_user(GHOST),
        directory.revoke_sessions(GHOST),
    ]
    for call in calls:
        with pytest.raises(DirectoryNotFound):
            await call


async def test_an_unknown_group_or_licence_is_not_found(directory: DirectoryProvider) -> None:
    with pytest.raises(DirectoryNotFound):
        await directory.add_group(ANNA, "GRP-NOPE")
    with pytest.raises(DirectoryNotFound):
        await directory.assign_license(ANNA, "SKU-NOPE")


async def test_a_bad_upn_is_refused_before_anything_happens(directory: DirectoryProvider) -> None:
    with pytest.raises(InvalidUpn):
        await directory.create_user("someone@evil.com", "Evil")
    assert await directory.get_account("someone@test.example.com") is None


async def test_upn_case_does_not_make_a_second_account(directory: DirectoryProvider) -> None:
    shouted = ANNA.replace("anna", "ANNA")
    assert (await directory.create_user(shouted, "Anna Test")).outcome is DONE
