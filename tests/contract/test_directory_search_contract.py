# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Name search every directory must offer. It uses the providers of the directory contract."""

import pytest

from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.interfaces.directory import DirectoryProvider, InvalidName

from ..factories import DOMAIN
from .test_directory_contract import FACTORIES, Factory


def _person(local: str, name: str, *, enabled: bool = True) -> DirectoryAccount:
    return DirectoryAccount(upn=f"{local}@{DOMAIN}", display_name=name, enabled=enabled)


PEOPLE = [
    _person("anna.schmidt", "Anna Schmidt", enabled=False),
    _person("anna.schmidt2", "Anna Schmidt"),
    _person("thomas.mueller", "Thomas Müller"),
    _person("thomas.muellner", "Thomas Müllner"),
    _person("markus.weber", "Markus Weber"),
    _person("marcus.weber", "Marcus Weber"),
]


@pytest.fixture(params=FACTORIES, ids=lambda factory: factory.__name__)
def directory(request: pytest.FixtureRequest) -> DirectoryProvider:
    factory: Factory = request.param
    return factory(PEOPLE)


async def _found(directory: DirectoryProvider, name: str) -> list[str]:
    return [account.upn.split("@")[0] for account in await directory.find_by_name(name)]


async def test_everyone_with_the_name_is_found_disabled_or_not_in_a_fixed_order(
    directory: DirectoryProvider,
) -> None:
    # Sorted by the whole UPN, and "2" comes before "@".
    assert await _found(directory, "Anna Schmidt") == ["anna.schmidt2", "anna.schmidt"]


@pytest.mark.parametrize("name", ["Thomas Müller", "thomas  mueller", "THOMAS MÜLLER"])
async def test_another_spelling_of_the_name_finds_the_same_person(
    directory: DirectoryProvider, name: str
) -> None:
    assert await _found(directory, name) == ["thomas.mueller"]


async def test_the_account_is_returned_whole(directory: DirectoryProvider) -> None:
    (account,) = await directory.find_by_name("Markus Weber")
    assert account == PEOPLE[4]


@pytest.mark.parametrize(
    "name", ["Anna Schmid", "Anna", "Weber", "Schmidt Anna", "Anna Schmidt Sales", "*", "%"]
)
async def test_a_similar_or_partial_name_finds_nobody(
    directory: DirectoryProvider, name: str
) -> None:
    assert await _found(directory, name) == []


@pytest.mark.parametrize("blank", ["", "  ", "\n"])
async def test_a_blank_name_is_refused(directory: DirectoryProvider, blank: str) -> None:
    with pytest.raises(InvalidName):
        await directory.find_by_name(blank)


async def test_a_user_created_later_is_found(directory: DirectoryProvider) -> None:
    await directory.create_user(f"new.person@{DOMAIN}", "New Person")
    assert await _found(directory, "New Person") == ["new.person"]
