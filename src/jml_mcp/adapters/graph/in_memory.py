# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Iterable

from jml_mcp.core.entities.directory import ChangeOutcome, ChangeResult, DirectoryAccount
from jml_mcp.core.interfaces.directory import (
    DirectoryConflict,
    DirectoryError,
    DirectoryNotFound,
    DirectoryProvider,
)

_IN_PLACE = ChangeResult(outcome=ChangeOutcome.ALREADY_DONE, detail="already in place")


class InMemoryDirectory(DirectoryProvider):
    """A fake Entra tenant for tests, demos and local runs. State lives in memory only.

    It copies two rules of Graph that matter for plan order: a UPN is unique whatever its case,
    and a licence needs a usage location first (both from memory, not verified against the docs).
    It enforces no policy. Groups the policy forbids can exist here, as in a real tenant.
    """

    def __init__(
        self,
        accounts: Iterable[DirectoryAccount],
        upn_domain: str,
        groups: Iterable[str],
        licenses: Iterable[str],
    ) -> None:
        super().__init__(upn_domain)
        self._accounts: dict[str, DirectoryAccount] = {}
        for account in accounts:
            if account.upn.casefold() in self._accounts:
                raise ValueError(f"{account.upn} appears twice in the seed")
            self._accounts[account.upn.casefold()] = account
        self._groups = frozenset(groups)
        self._licenses = frozenset(licenses)
        self._failures: list[DirectoryError] = []

    def fail_next(self, error: DirectoryError) -> None:
        """Make the next call, read or write, raise this error. Used to test retries."""
        self._failures.append(error)

    def _gate(self) -> None:
        if self._failures:
            raise self._failures.pop(0)

    def _get(self, upn: str) -> DirectoryAccount:
        account = self._accounts.get(upn.casefold())
        if account is None:
            raise DirectoryNotFound("no such user")
        return account

    def _change(self, account: DirectoryAccount, detail: str, **update: object) -> ChangeResult:
        self._accounts[account.upn.casefold()] = account.model_copy(update=update)
        return ChangeResult(outcome=ChangeOutcome.APPLIED, detail=detail)

    async def _find_account(self, upn: str) -> DirectoryAccount | None:
        self._gate()
        return self._accounts.get(upn.casefold())

    async def _search_name(self, name: str) -> Iterable[DirectoryAccount]:
        self._gate()
        return tuple(self._accounts.values())

    async def _create_user(self, upn: str, display_name: str) -> ChangeResult:
        self._gate()
        if upn.casefold() in self._accounts:
            return _IN_PLACE
        new = DirectoryAccount(upn=upn, display_name=display_name, enabled=False)
        self._accounts[upn.casefold()] = new
        return ChangeResult(outcome=ChangeOutcome.APPLIED, detail="user created, disabled")

    async def _set_usage_location(self, upn: str, location: str) -> ChangeResult:
        self._gate()
        account = self._get(upn)
        if account.usage_location == location:
            return _IN_PLACE
        return self._change(account, "usage location set", usage_location=location)

    async def _add_group(self, upn: str, group: str) -> ChangeResult:
        self._gate()
        account = self._get(upn)
        if group not in self._groups:
            raise DirectoryNotFound("no such group")
        if group in account.groups:
            return _IN_PLACE
        return self._change(account, "group added", groups=account.groups | {group})

    async def _remove_group(self, upn: str, group: str) -> ChangeResult:
        self._gate()
        account = self._get(upn)
        if group not in account.groups:
            return _IN_PLACE
        return self._change(account, "group removed", groups=account.groups - {group})

    async def _assign_license(self, upn: str, sku: str) -> ChangeResult:
        self._gate()
        account = self._get(upn)
        if sku not in self._licenses:
            raise DirectoryNotFound("no such licence")
        if sku in account.licenses:
            return _IN_PLACE
        if account.usage_location is None:
            raise DirectoryConflict("a licence needs a usage location first")
        return self._change(account, "licence assigned", licenses=account.licenses | {sku})

    async def _remove_license(self, upn: str, sku: str) -> ChangeResult:
        self._gate()
        account = self._get(upn)
        if sku not in account.licenses:
            return _IN_PLACE
        return self._change(account, "licence removed", licenses=account.licenses - {sku})

    async def _disable_user(self, upn: str) -> ChangeResult:
        self._gate()
        account = self._get(upn)
        if not account.enabled:
            return _IN_PLACE
        return self._change(account, "user disabled", enabled=False)

    async def _revoke_sessions(self, upn: str) -> ChangeResult:
        self._gate()
        self._get(upn)
        return ChangeResult(outcome=ChangeOutcome.APPLIED, detail="sessions revoked")
