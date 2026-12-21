# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A directory that only records what it is asked, for tests of the layers above it."""

from jml_mcp.core.entities.directory import ChangeOutcome, ChangeResult, DirectoryAccount
from jml_mcp.core.interfaces.directory import DirectoryProvider

from .factories import DOMAIN


class SpyDirectory(DirectoryProvider):
    def __init__(self) -> None:
        super().__init__(DOMAIN)
        self.calls: list[tuple[str, ...]] = []
        self.people: list[DirectoryAccount] = []

    def _done(self, *call: str) -> ChangeResult:
        self.calls.append(call)
        return ChangeResult(outcome=ChangeOutcome.APPLIED, detail="spy")

    async def _find_account(self, upn: str) -> DirectoryAccount | None:
        self.calls.append(("get_account", upn))
        return None

    async def _search_name(self, name: str) -> list[DirectoryAccount]:
        self.calls.append(("find_by_name", name))
        return self.people

    async def _create_user(self, upn: str, display_name: str) -> ChangeResult:
        return self._done("create_user", upn, display_name)

    async def _set_usage_location(self, upn: str, location: str) -> ChangeResult:
        return self._done("set_usage_location", upn, location)

    async def _add_group(self, upn: str, group: str) -> ChangeResult:
        return self._done("add_group", upn, group)

    async def _remove_group(self, upn: str, group: str) -> ChangeResult:
        return self._done("remove_group", upn, group)

    async def _assign_license(self, upn: str, sku: str) -> ChangeResult:
        return self._done("assign_license", upn, sku)

    async def _remove_license(self, upn: str, sku: str) -> ChangeResult:
        return self._done("remove_license", upn, sku)

    async def _disable_user(self, upn: str) -> ChangeResult:
        return self._done("disable_user", upn)

    async def _revoke_sessions(self, upn: str) -> ChangeResult:
        return self._done("revoke_sessions", upn)
