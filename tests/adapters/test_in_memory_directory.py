# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What is specific to the fake: failure injection and the rules it copies from Graph."""

import pytest

from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.core.entities.directory import ChangeOutcome, DirectoryAccount
from jml_mcp.core.interfaces.directory import (
    DirectoryConflict,
    DirectoryError,
    DirectoryThrottled,
)

from ..factories import DOMAIN

BARE = "bare.user@test.example.com"
LOCATED = "located.user@test.example.com"


def _directory() -> InMemoryDirectory:
    accounts = [
        DirectoryAccount(upn=BARE, display_name="Bare User"),
        DirectoryAccount(upn=LOCATED, display_name="Located User", usage_location="DE"),
    ]
    return InMemoryDirectory(
        accounts, DOMAIN, groups={"GRP-A", "GRP-IT-Admins"}, licenses={"SKU-A"}
    )


async def test_a_licence_needs_a_usage_location_first() -> None:
    """Graph refuses it as well (from memory, not verified). The plan order must respect it."""
    directory = _directory()
    with pytest.raises(DirectoryConflict):
        await directory.assign_license(BARE, "SKU-A")
    await directory.set_usage_location(BARE, "DE")
    assert (await directory.assign_license(BARE, "SKU-A")).outcome is ChangeOutcome.APPLIED


async def test_an_injected_failure_hits_the_next_call_only_and_changes_nothing() -> None:
    directory = _directory()
    directory.fail_next(DirectoryThrottled(retry_after_seconds=5))
    with pytest.raises(DirectoryThrottled) as raised:
        await directory.add_group(LOCATED, "GRP-A")
    assert raised.value.retry_after_seconds == 5
    account = await directory.get_account(LOCATED)
    assert account is not None and not account.groups
    assert (await directory.add_group(LOCATED, "GRP-A")).outcome is ChangeOutcome.APPLIED


async def test_injected_failures_come_out_in_order_and_reads_count_too() -> None:
    directory = _directory()
    directory.fail_next(DirectoryError("first"))
    directory.fail_next(DirectoryError("second"))
    with pytest.raises(DirectoryError, match="first"):
        await directory.get_account(BARE)
    with pytest.raises(DirectoryError, match="second"):
        await directory.disable_user(BARE)
    assert await directory.get_account(BARE) is not None


async def test_a_bad_upn_does_not_use_up_an_injected_failure() -> None:
    directory = _directory()
    directory.fail_next(DirectoryError("pending"))
    with pytest.raises(DirectoryError, match="not a valid"):
        await directory.get_account("someone@evil.com")
    with pytest.raises(DirectoryError, match="pending"):
        await directory.get_account(BARE)


async def test_the_fake_does_not_enforce_policy_that_is_the_engines_job() -> None:
    """An admin group in the tenant can be added here. Only the policy engine stops it."""
    directory = _directory()
    result = await directory.add_group(LOCATED, "GRP-IT-Admins")
    assert result.outcome is ChangeOutcome.APPLIED


async def test_the_accounts_it_was_built_from_are_copied() -> None:
    accounts = [DirectoryAccount(upn=BARE, display_name="Bare User")]
    directory = InMemoryDirectory(accounts, DOMAIN, groups={"GRP-A"}, licenses=set())
    accounts.clear()
    assert await directory.get_account(BARE) is not None


def test_the_same_upn_twice_in_the_seed_is_refused() -> None:
    twice = [
        DirectoryAccount(upn=BARE, display_name="One"),
        DirectoryAccount(upn=BARE.upper().replace("TEST.EXAMPLE.COM", DOMAIN), display_name="Two"),
    ]
    with pytest.raises(ValueError, match="twice"):
        InMemoryDirectory(twice, DOMAIN, groups=set(), licenses=set())


async def test_a_failed_name_search_is_an_error_and_never_an_empty_answer() -> None:
    directory = _directory()
    directory.fail_next(DirectoryError("down"))
    with pytest.raises(DirectoryError, match="down"):
        await directory.find_by_name("Bare User")
    assert len(await directory.find_by_name("Bare User")) == 1
