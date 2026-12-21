# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The dry-run layer must never change the directory behind it and never claim it did."""

from collections.abc import Awaitable, Callable

import pytest

from jml_mcp.adapters.graph.dry_run import DryRunDirectory
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.core.entities.directory import ChangeOutcome, ChangeResult, DirectoryAccount
from jml_mcp.core.interfaces.directory import (
    DirectoryConflict,
    DirectoryReader,
    DirectoryThrottled,
    InvalidUpn,
)

from ..factories import DOMAIN

ANNA = "anna.test@test.example.com"
DISABLED = "gone.user@test.example.com"
NO_LOCATION = "no.location@test.example.com"
NEW = "new.person@test.example.com"
KNOWN = (ANNA, DISABLED, NO_LOCATION)
Write = Callable[[DryRunDirectory, str], Awaitable[ChangeResult]]


def _accounts() -> list[DirectoryAccount]:
    return [
        DirectoryAccount(
            upn=ANNA,
            display_name="Anna Test",
            usage_location="DE",
            groups=frozenset({"GRP-A"}),
            licenses=frozenset({"SKU-A"}),
        ),
        DirectoryAccount(
            upn=DISABLED, display_name="Gone User", enabled=False, usage_location="DE"
        ),
        DirectoryAccount(upn=NO_LOCATION, display_name="No Location"),
    ]


def _inner() -> InMemoryDirectory:
    return InMemoryDirectory(_accounts(), DOMAIN, groups={"GRP-A", "GRP-B"}, licenses={"SKU-A"})


WRITES: dict[str, Write] = {
    "create_user": lambda d, upn: d.create_user(upn, "New Name"),
    "set_usage_location": lambda d, upn: d.set_usage_location(upn, "FR"),
    "add_group": lambda d, upn: d.add_group(upn, "GRP-B"),
    "remove_group": lambda d, upn: d.remove_group(upn, "GRP-A"),
    "assign_license": lambda d, upn: d.assign_license(upn, "SKU-B"),
    "remove_license": lambda d, upn: d.remove_license(upn, "SKU-A"),
    "disable_user": lambda d, upn: d.disable_user(upn),
    "revoke_sessions": lambda d, upn: d.revoke_sessions(upn),
}


async def _snapshot(inner: InMemoryDirectory) -> dict[str, DirectoryAccount | None]:
    return {upn: await inner.get_account(upn) for upn in (*KNOWN, NEW)}


@pytest.mark.parametrize("name", list(WRITES))
@pytest.mark.parametrize("upn", [ANNA, DISABLED, NEW])
async def test_no_write_ever_reaches_the_directory_behind_it(name: str, upn: str) -> None:
    inner = _inner()
    before = await _snapshot(inner)
    await WRITES[name](DryRunDirectory(inner, DOMAIN), upn)
    assert await _snapshot(inner) == before


@pytest.mark.parametrize("name", list(WRITES))
@pytest.mark.parametrize("upn", [ANNA, DISABLED, NEW])
async def test_no_write_is_ever_reported_as_applied(name: str, upn: str) -> None:
    result = await WRITES[name](DryRunDirectory(_inner(), DOMAIN), upn)
    assert result.outcome in (ChangeOutcome.SIMULATED, ChangeOutcome.ALREADY_DONE)


async def test_a_change_that_would_happen_is_simulated() -> None:
    dry = DryRunDirectory(_inner(), DOMAIN)
    assert (await dry.add_group(ANNA, "GRP-B")).outcome is ChangeOutcome.SIMULATED
    assert (await dry.set_usage_location(ANNA, "FR")).outcome is ChangeOutcome.SIMULATED
    assert (await dry.disable_user(ANNA)).outcome is ChangeOutcome.SIMULATED
    assert (await dry.revoke_sessions(ANNA)).outcome is ChangeOutcome.SIMULATED


async def test_a_change_that_is_already_in_place_says_so() -> None:
    dry = DryRunDirectory(_inner(), DOMAIN)
    assert (await dry.create_user(ANNA, "Anna Test")).outcome is ChangeOutcome.ALREADY_DONE
    assert (await dry.set_usage_location(ANNA, "DE")).outcome is ChangeOutcome.ALREADY_DONE
    assert (await dry.add_group(ANNA, "GRP-A")).outcome is ChangeOutcome.ALREADY_DONE
    assert (await dry.remove_group(ANNA, "GRP-B")).outcome is ChangeOutcome.ALREADY_DONE
    assert (await dry.assign_license(ANNA, "SKU-A")).outcome is ChangeOutcome.ALREADY_DONE
    assert (await dry.remove_license(ANNA, "SKU-B")).outcome is ChangeOutcome.ALREADY_DONE
    assert (await dry.disable_user(DISABLED)).outcome is ChangeOutcome.ALREADY_DONE


async def test_a_user_who_does_not_exist_yet_is_simulated_and_never_not_found() -> None:
    """A plan creates the user first, so the steps after it must still preview."""
    dry = DryRunDirectory(_inner(), DOMAIN)
    for name in WRITES:
        assert (await WRITES[name](dry, NEW)).outcome is ChangeOutcome.SIMULATED, name


async def test_a_licence_without_a_usage_location_is_refused_as_the_directory_would() -> None:
    inner = _inner()
    dry = DryRunDirectory(inner, DOMAIN)
    with pytest.raises(DirectoryConflict):
        await dry.assign_license(NO_LOCATION, "SKU-A")
    assert dry.planned == ()
    with pytest.raises(DirectoryConflict):
        await inner.assign_license(NO_LOCATION, "SKU-A")


async def test_a_location_simulated_earlier_in_the_run_counts_for_the_licence() -> None:
    """A correct plan sets the location first. Its preview must not fail on the licence."""
    inner = _inner()
    dry = DryRunDirectory(inner, DOMAIN)
    assert (await dry.set_usage_location(NO_LOCATION, "DE")).outcome is ChangeOutcome.SIMULATED
    assert (await dry.assign_license(NO_LOCATION, "SKU-A")).outcome is ChangeOutcome.SIMULATED
    account = await inner.get_account(NO_LOCATION)
    assert account is not None and account.usage_location is None


async def test_a_location_simulated_for_someone_else_does_not_count() -> None:
    dry = DryRunDirectory(_inner(), DOMAIN)
    await dry.set_usage_location(ANNA, "FR")
    with pytest.raises(DirectoryConflict):
        await dry.assign_license(NO_LOCATION.upper().replace("TEST.EXAMPLE.COM", DOMAIN), "SKU-A")


async def test_a_new_wrapper_around_the_same_reader_starts_clean() -> None:
    """One wrapper per plan: a location simulated for one ticket must not count for the next."""
    inner = _inner()
    first = DryRunDirectory(inner, DOMAIN)
    await first.set_usage_location(NO_LOCATION, "DE")
    second = DryRunDirectory(inner, DOMAIN)
    with pytest.raises(DirectoryConflict):
        await second.assign_license(NO_LOCATION, "SKU-A")
    assert second.planned == ()


async def test_a_licence_already_held_is_already_done_even_without_a_location() -> None:
    accounts = [DirectoryAccount(upn=NEW, display_name="N", licenses=frozenset({"SKU-A"}))]
    reader = InMemoryDirectory(accounts, DOMAIN, groups=set(), licenses={"SKU-A"})
    result = await DryRunDirectory(reader, DOMAIN).assign_license(NEW, "SKU-A")
    assert result.outcome is ChangeOutcome.ALREADY_DONE


async def test_every_call_is_recorded_in_order_and_the_log_cannot_be_edited() -> None:
    dry = DryRunDirectory(_inner(), DOMAIN)
    await dry.create_user(NEW, "New Name")
    await dry.add_group(NEW, "GRP-A")
    await dry.assign_license(NEW, "SKU-A")
    actions = [(change.action, change.upn, change.argument) for change in dry.planned]
    assert actions == [
        ("create_user", NEW, "New Name"),
        ("add_group", NEW, "GRP-A"),
        ("assign_license", NEW, "SKU-A"),
    ]
    assert isinstance(dry.planned, tuple)


async def test_a_bad_upn_is_refused_and_not_recorded() -> None:
    dry = DryRunDirectory(_inner(), DOMAIN)
    with pytest.raises(InvalidUpn):
        await dry.disable_user("someone@evil.com")
    assert dry.planned == ()


async def test_it_needs_only_a_reader_so_it_has_nothing_to_write_with() -> None:
    class _ReadOnly(DirectoryReader):
        async def _find_account(self, upn: str) -> DirectoryAccount | None:
            return None

        async def _search_name(self, name: str) -> list[DirectoryAccount]:
            return []

    dry = DryRunDirectory(_ReadOnly(DOMAIN), DOMAIN)
    assert (await dry.create_user(NEW, "New Name")).outcome is ChangeOutcome.SIMULATED


async def test_a_failing_read_is_not_hidden() -> None:
    inner = _inner()
    inner.fail_next(DirectoryThrottled(retry_after_seconds=3))
    with pytest.raises(DirectoryThrottled):
        await DryRunDirectory(inner, DOMAIN).add_group(ANNA, "GRP-B")
