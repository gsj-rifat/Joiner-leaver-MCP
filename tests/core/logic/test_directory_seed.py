# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Seed people become accounts that hold exactly what their role grants."""

import pytest

from jml_mcp.core.entities.config import Role, RoleMatrix
from jml_mcp.core.entities.directory import DirectorySeed
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.settings_builder import ConfigError


def _matrix() -> RoleMatrix:
    roles = {
        "a": Role(names={}, aliases=(), groups=("GRP-A", "GRP-All"), license="SKU-A"),
        "b": Role(names={}, aliases=(), groups=("GRP-B",), license="SKU-B"),
    }
    return RoleMatrix(company="Test GmbH", roles=roles)


def _seed(upn: str, role: str, name: str = "Some One") -> DirectorySeed:
    return DirectorySeed(upn=upn, display_name=name, role=role)


def test_an_account_holds_the_groups_and_licence_of_its_role() -> None:
    accounts = build_accounts([_seed("a@test.example.com", "a")], _matrix(), "DE")
    account = accounts[0]
    assert account.groups == {"GRP-A", "GRP-All"}
    assert account.licenses == {"SKU-A"}
    assert account.usage_location == "DE" and account.enabled


def test_each_person_gets_their_own_role_and_keeps_their_name_and_order() -> None:
    seeds = [_seed("a@test.example.com", "a", "Ann"), _seed("b@test.example.com", "b", "Bob")]
    first, second = build_accounts(seeds, _matrix(), "DE")
    assert (first.display_name, first.groups) == ("Ann", {"GRP-A", "GRP-All"})
    assert (second.display_name, second.groups) == ("Bob", {"GRP-B"})


def test_an_unknown_role_fails_fast_and_names_it() -> None:
    with pytest.raises(ConfigError, match="ghost"):
        build_accounts([_seed("a@test.example.com", "ghost")], _matrix(), "DE")


@pytest.mark.parametrize("second", ["a@test.example.com", "A@TEST.example.com"])
def test_the_same_upn_twice_fails_fast_whatever_its_case(second: str) -> None:
    seeds = [_seed("a@test.example.com", "a"), _seed(second, "b")]
    with pytest.raises(ConfigError, match="twice"):
        build_accounts(seeds, _matrix(), "DE")
