# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""`check_user`: a missing user is an answer, and a failed lookup must never look like one."""

import pytest
from fastmcp.exceptions import ToolError

from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.interfaces.directory import DirectoryError, DirectoryThrottled
from jml_mcp.tools.read import DISPLAY_NAME_LIMIT, check_user

from ..directory_spy import SpyDirectory
from ..factories import DOMAIN, USER

GROUPS = frozenset(f"GRP-{letter}" for letter in "HCAFBGED")
LICENSES = frozenset(f"SKU-{letter}" for letter in "DBCA")


def _directory(**overrides: object) -> InMemoryDirectory:
    fields: dict[str, object] = {
        "upn": USER,
        "display_name": "Max Muster",
        "enabled": False,
        "usage_location": "DE",
        "groups": GROUPS,
        "licenses": LICENSES,
    }
    account = DirectoryAccount.model_validate(fields | overrides)
    return InMemoryDirectory([account], DOMAIN, groups=GROUPS, licenses=LICENSES)


async def test_an_existing_user_is_returned_with_the_current_state() -> None:
    result = await check_user(_directory(), USER)
    assert result.exists
    assert result.account == DirectoryAccount(
        upn=USER,
        display_name="Max Muster",
        enabled=False,
        usage_location="DE",
        groups=GROUPS,
        licenses=LICENSES,
    )


async def test_a_missing_user_is_an_answer_not_an_error() -> None:
    result = await check_user(_directory(), f"new.person@{DOMAIN}")
    assert not result.exists
    assert result.model_dump(mode="json") == {"account": None, "exists": False}


async def test_groups_and_licences_are_sorted_so_the_same_state_reads_the_same() -> None:
    account = (await check_user(_directory(), USER)).model_dump(mode="json")["account"]
    assert account["groups"] == sorted(GROUPS)
    assert account["licenses"] == sorted(LICENSES)


async def test_the_display_name_is_cleaned_and_capped_like_any_text_people_write() -> None:
    dirty = "Max\u200b\nMuster\u202e " + "y" * DISPLAY_NAME_LIMIT
    account = (await check_user(_directory(display_name=dirty), USER)).account
    assert account is not None
    assert account.display_name.startswith("Max Muster y")
    assert "\n" not in account.display_name
    assert len(account.display_name) <= DISPLAY_NAME_LIMIT


@pytest.mark.parametrize(
    "upn", ["", "max", "max@evil.example", f" {USER}", f"{USER}/../x", f"{USER}.evil.example"]
)
async def test_a_bad_upn_is_refused_before_the_directory_is_asked(upn: str) -> None:
    spy = SpyDirectory()
    with pytest.raises(ToolError, match="not a valid UPN") as raised:
        await check_user(spy, upn)
    assert spy.calls == []
    assert "evil" not in str(raised.value)


async def test_a_failed_lookup_is_an_error_and_does_not_leak_its_details() -> None:
    directory = _directory()
    directory.fail_next(DirectoryError("https://secret.example refused token abc"))
    with pytest.raises(ToolError, match="could not be reached") as raised:
        await check_user(directory, USER)
    assert "secret" not in str(raised.value) and "token" not in str(raised.value)


async def test_a_throttled_lookup_says_when_to_try_again() -> None:
    directory = _directory()
    directory.fail_next(DirectoryThrottled(12.5))
    with pytest.raises(ToolError, match=r"busy, try again in 13 seconds"):
        await check_user(directory, USER)


async def test_the_tool_only_reads() -> None:
    spy = SpyDirectory()
    await check_user(spy, USER)
    assert spy.calls == [("get_account", USER)]
