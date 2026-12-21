# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Sequence

from jml_mcp.core.entities.config import RoleMatrix
from jml_mcp.core.entities.directory import DirectoryAccount, DirectorySeed
from jml_mcp.core.logic.settings_builder import ConfigError


def build_accounts(
    seeds: Sequence[DirectorySeed], matrix: RoleMatrix, usage_location: str
) -> list[DirectoryAccount]:
    """Expand the demo people into accounts: each holds exactly what its role grants."""
    seen: set[str] = set()
    accounts = []
    for seed in seeds:
        role = matrix.roles.get(seed.role)
        if role is None:
            raise ConfigError(f"demo directory: {seed.upn} has an unknown role {seed.role!r}")
        if seed.upn.casefold() in seen:
            raise ConfigError(f"demo directory: {seed.upn} appears twice")
        seen.add(seed.upn.casefold())
        accounts.append(
            DirectoryAccount(
                upn=seed.upn,
                display_name=seed.display_name,
                usage_location=usage_location,
                groups=frozenset(role.groups),
                licenses=frozenset({role.license}),
            )
        )
    return accounts
