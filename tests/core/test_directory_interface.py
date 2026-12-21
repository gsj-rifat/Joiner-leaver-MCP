# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The base classes check the UPN, so no implementation can act on one that was not checked."""

import dataclasses
from collections.abc import Awaitable, Callable

import pytest
from pydantic import ValidationError

from jml_mcp.core.entities.directory import ChangeOutcome, ChangeResult, DirectoryAccount
from jml_mcp.core.interfaces.directory import (
    Directory,
    DirectoryError,
    DirectoryNotFound,
    DirectoryProvider,
    DirectoryReader,
    DirectoryThrottled,
    DirectoryWriter,
    InvalidName,
    InvalidUpn,
)

from ..directory_spy import SpyDirectory
from ..factories import USER

Call = Callable[[SpyDirectory, str], Awaitable[object]]
CALLS: dict[str, Call] = {
    "get_account": lambda d, upn: d.get_account(upn),
    "create_user": lambda d, upn: d.create_user(upn, "Max Muster"),
    "set_usage_location": lambda d, upn: d.set_usage_location(upn, "DE"),
    "add_group": lambda d, upn: d.add_group(upn, "GRP-A"),
    "remove_group": lambda d, upn: d.remove_group(upn, "GRP-A"),
    "assign_license": lambda d, upn: d.assign_license(upn, "SKU-A"),
    "remove_license": lambda d, upn: d.remove_license(upn, "SKU-A"),
    "disable_user": lambda d, upn: d.disable_user(upn),
    "revoke_sessions": lambda d, upn: d.revoke_sessions(upn),
}
BAD_UPNS = [
    "someone@evil.com",
    "someone@test.example.com.evil.com",
    " max.muster@test.example.com",
    "max.muster@test.example.com ",
    "not-an-upn",
    "",
    "max.muster@test.example.com/../x",
]


@pytest.mark.parametrize("name", list(CALLS))
@pytest.mark.parametrize("upn", BAD_UPNS)
async def test_a_bad_upn_never_reaches_the_implementation(name: str, upn: str) -> None:
    spy = SpyDirectory()
    with pytest.raises(InvalidUpn):
        await CALLS[name](spy, upn)
    assert spy.calls == []


async def test_a_bad_upn_is_not_echoed_in_the_error() -> None:
    with pytest.raises(InvalidUpn) as raised:
        await SpyDirectory().disable_user("leak@evil.com?token=secret")
    assert "secret" not in str(raised.value) and "evil" not in str(raised.value)


@pytest.mark.parametrize("name", list(CALLS))
async def test_a_valid_upn_is_passed_on_unchanged(name: str) -> None:
    spy = SpyDirectory()
    await CALLS[name](spy, USER)
    assert [call[0:2] for call in spy.calls] == [(name, USER)]


async def test_the_result_of_the_implementation_is_returned() -> None:
    result = await SpyDirectory().add_group(USER, "GRP-A")
    assert result == ChangeResult(outcome=ChangeOutcome.APPLIED, detail="spy")


async def test_near_matches_of_an_implementation_never_get_through() -> None:
    """A real directory may only offer a loose search, so the base class keeps the exact name."""
    spy = SpyDirectory()
    spy.people = [
        DirectoryAccount(upn=f"p{n}@test.example.com", display_name=name)
        for n, name in enumerate(["Max Musterfrau", "Max Muster", "Maximilian Muster"])
    ]
    assert await spy.find_by_name("max muster") == (spy.people[1],)


async def test_a_blank_name_never_reaches_the_implementation() -> None:
    spy = SpyDirectory()
    with pytest.raises(InvalidName):
        await spy.find_by_name(" ")
    assert spy.calls == []


def test_there_is_no_way_to_delete_a_user() -> None:
    names = [name.lower() for name in dir(DirectoryProvider)]
    assert not [name for name in names if "delete" in name or "remove_user" in name]


def test_an_implementation_must_provide_every_operation() -> None:
    class _Incomplete(DirectoryWriter):
        pass

    with pytest.raises(TypeError):
        _Incomplete("test.example.com")  # type: ignore[abstract]


def test_a_reader_alone_can_be_built_and_has_no_write_methods() -> None:
    class _ReadOnly(DirectoryReader):
        async def _find_account(self, upn: str) -> DirectoryAccount | None:
            return None

        async def _search_name(self, name: str) -> list[DirectoryAccount]:
            return []

    reader = _ReadOnly("test.example.com")
    assert not hasattr(reader, "add_group") and not hasattr(reader, "create_user")


def test_all_directory_errors_share_a_base_and_the_throttle_says_when_to_retry() -> None:
    for error in (DirectoryNotFound, InvalidName, InvalidUpn, DirectoryThrottled):
        assert issubclass(error, DirectoryError)
    assert DirectoryThrottled(retry_after_seconds=7).retry_after_seconds == 7


def test_the_directory_bundle_hands_out_a_writer_per_plan_and_is_frozen() -> None:
    spy = SpyDirectory()
    bundle = Directory(reader=spy, writer_for_plan=lambda: spy)
    assert bundle.reader is spy and bundle.writer_for_plan() is spy
    with pytest.raises(dataclasses.FrozenInstanceError):
        bundle.reader = spy  # type: ignore[misc]


def test_account_and_result_are_immutable_and_reject_unknown_fields() -> None:
    account = DirectoryAccount(upn=USER, display_name="Max Muster")
    assert account.enabled and account.groups == frozenset() and account.usage_location is None
    with pytest.raises(ValidationError):
        account.enabled = False  # type: ignore[misc]
    with pytest.raises(ValidationError):
        DirectoryAccount(upn=USER, display_name="Max", is_admin=True)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        DirectoryAccount(upn="", display_name="Max")


def test_the_outcomes_are_the_three_the_design_names() -> None:
    assert {outcome.value for outcome in ChangeOutcome} == {"applied", "already_done", "simulated"}
