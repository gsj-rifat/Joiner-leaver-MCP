# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Callable

from jml_mcp.core.entities.directory import (
    ChangeOutcome,
    ChangeResult,
    DirectoryAccount,
    PlannedChange,
)
from jml_mcp.core.interfaces.directory import DirectoryConflict, DirectoryReader, DirectoryWriter


class DryRunDirectory(DirectoryWriter):
    """A writer that cannot write. It holds only a reader, so there is no write path to forget.

    It looks at the current state to tell a change that would happen (SIMULATED) from one that is
    already in place (ALREADY_DONE). A user who does not exist yet is simulated, because an earlier
    step of the same plan creates them. It never answers APPLIED. Use one wrapper per plan: what it
    simulated counts for the rest of that plan only.

    A licence for a user who exists but has no usage location is refused, as the directory would
    refuse it, unless this run already simulated a location for them. It cannot see the tenant's
    groups and licences, so an unknown one is simulated where the directory would say not found.
    """

    def __init__(self, reader: DirectoryReader, upn_domain: str) -> None:
        super().__init__(upn_domain)
        self._reader = reader
        self._planned: list[PlannedChange] = []
        self._located: set[str] = set()

    @property
    def planned(self) -> tuple[PlannedChange, ...]:
        return tuple(self._planned)

    async def _simulate(
        self,
        action: str,
        upn: str,
        argument: str | None,
        in_place: Callable[[DirectoryAccount], bool],
        refused: Callable[[DirectoryAccount], bool] = lambda a: False,
    ) -> ChangeResult:
        account = await self._reader.get_account(upn)
        if account is not None and not in_place(account) and refused(account):
            raise DirectoryConflict("a licence needs a usage location first")
        self._planned.append(PlannedChange(action=action, upn=upn, argument=argument))
        if account is not None and in_place(account):
            return ChangeResult(outcome=ChangeOutcome.ALREADY_DONE, detail="already in place")
        return ChangeResult(outcome=ChangeOutcome.SIMULATED, detail=f"dry run: would {action}")

    async def _create_user(self, upn: str, display_name: str) -> ChangeResult:
        return await self._simulate("create_user", upn, display_name, lambda a: True)

    async def _set_usage_location(self, upn: str, location: str) -> ChangeResult:
        result = await self._simulate(
            "set_usage_location", upn, location, lambda a: a.usage_location == location
        )
        self._located.add(upn.casefold())
        return result

    async def _add_group(self, upn: str, group: str) -> ChangeResult:
        return await self._simulate("add_group", upn, group, lambda a: group in a.groups)

    async def _remove_group(self, upn: str, group: str) -> ChangeResult:
        return await self._simulate("remove_group", upn, group, lambda a: group not in a.groups)

    async def _assign_license(self, upn: str, sku: str) -> ChangeResult:
        def unlocated(account: DirectoryAccount) -> bool:
            return account.usage_location is None and upn.casefold() not in self._located

        return await self._simulate(
            "assign_license", upn, sku, lambda a: sku in a.licenses, refused=unlocated
        )

    async def _remove_license(self, upn: str, sku: str) -> ChangeResult:
        return await self._simulate("remove_license", upn, sku, lambda a: sku not in a.licenses)

    async def _disable_user(self, upn: str) -> ChangeResult:
        return await self._simulate("disable_user", upn, None, lambda a: not a.enabled)

    async def _revoke_sessions(self, upn: str) -> ChangeResult:
        return await self._simulate("revoke_sessions", upn, None, lambda a: False)
