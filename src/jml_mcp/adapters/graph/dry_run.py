from collections.abc import Callable

from jml_mcp.core.entities.directory import (
    ChangeOutcome,
    ChangeResult,
    DirectoryAccount,
    PlannedChange,
)
from jml_mcp.core.interfaces.directory import DirectoryReader, DirectoryWriter


class DryRunDirectory(DirectoryWriter):
    """A writer that cannot write. It holds only a reader, so there is no write path to forget.

    It looks at the current state to tell a change that would happen (SIMULATED) from one that is
    already in place (ALREADY_DONE). A user who does not exist yet is simulated, because an earlier
    step of the same plan creates them. It never answers APPLIED.
    """

    def __init__(self, reader: DirectoryReader, upn_domain: str) -> None:
        super().__init__(upn_domain)
        self._reader = reader
        self._planned: list[PlannedChange] = []

    @property
    def planned(self) -> tuple[PlannedChange, ...]:
        return tuple(self._planned)

    async def _simulate(
        self,
        action: str,
        upn: str,
        argument: str | None,
        in_place: Callable[[DirectoryAccount], bool],
    ) -> ChangeResult:
        account = await self._reader.get_account(upn)
        self._planned.append(PlannedChange(action=action, upn=upn, argument=argument))
        if account is not None and in_place(account):
            return ChangeResult(outcome=ChangeOutcome.ALREADY_DONE, detail="already in place")
        return ChangeResult(outcome=ChangeOutcome.SIMULATED, detail=f"dry run: would {action}")

    async def _create_user(self, upn: str, display_name: str) -> ChangeResult:
        return await self._simulate("create_user", upn, display_name, lambda a: True)

    async def _set_usage_location(self, upn: str, location: str) -> ChangeResult:
        return await self._simulate(
            "set_usage_location", upn, location, lambda a: a.usage_location == location
        )

    async def _add_group(self, upn: str, group: str) -> ChangeResult:
        return await self._simulate("add_group", upn, group, lambda a: group in a.groups)

    async def _remove_group(self, upn: str, group: str) -> ChangeResult:
        return await self._simulate("remove_group", upn, group, lambda a: group not in a.groups)

    async def _assign_license(self, upn: str, sku: str) -> ChangeResult:
        return await self._simulate("assign_license", upn, sku, lambda a: sku in a.licenses)

    async def _remove_license(self, upn: str, sku: str) -> ChangeResult:
        return await self._simulate("remove_license", upn, sku, lambda a: sku not in a.licenses)

    async def _disable_user(self, upn: str) -> ChangeResult:
        return await self._simulate("disable_user", upn, None, lambda a: not a.enabled)

    async def _revoke_sessions(self, upn: str) -> ChangeResult:
        return await self._simulate("revoke_sessions", upn, None, lambda a: False)
