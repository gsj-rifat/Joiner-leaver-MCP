# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from jml_mcp.core.entities.directory import ChangeResult, DirectoryAccount
from jml_mcp.core.logic.person_name import name_key
from jml_mcp.core.logic.upn import is_valid_upn


class DirectoryError(Exception):
    """The directory could not do it. Never carries a UPN, a credential or ticket text."""


class DirectoryNotFound(DirectoryError):
    """The user, group or licence does not exist."""


class DirectoryConflict(DirectoryError):
    """The directory refuses the change in its current state (a licence needs a location first)."""


class InvalidUpn(DirectoryError):
    """The UPN is not `local@<configured domain>`. It is refused before anything is asked."""


class InvalidName(DirectoryError):
    """The name is blank. It is refused before anything is asked."""


class DirectoryThrottled(DirectoryError):
    """The directory asked to slow down. The caller waits `retry_after_seconds` and retries."""

    def __init__(self, retry_after_seconds: float) -> None:
        super().__init__(f"throttled, retry after {retry_after_seconds} seconds")
        self.retry_after_seconds = retry_after_seconds


class UpnGuard:
    """Checks every UPN before an implementation sees it, so none can act on an unchecked one."""

    def __init__(self, upn_domain: str) -> None:
        self._upn_domain = upn_domain

    def _require_upn(self, upn: str) -> None:
        if not is_valid_upn(upn, self._upn_domain):
            raise InvalidUpn("not a valid UPN")


class DirectoryReader(UpnGuard, ABC):
    """Read access to the directory."""

    async def get_account(self, upn: str) -> DirectoryAccount | None:
        self._require_upn(upn)
        return await self._find_account(upn)

    async def find_by_name(self, name: str) -> tuple[DirectoryAccount, ...]:
        """Everyone with exactly this full name, disabled accounts too, sorted by UPN."""
        wanted = name_key(name)
        if not wanted:
            raise InvalidName("a name is needed")
        found = await self._search_name(name)
        exact = (account for account in found if name_key(account.display_name) == wanted)
        return tuple(sorted(exact, key=lambda account: account.upn))

    @abstractmethod
    async def _find_account(self, upn: str) -> DirectoryAccount | None: ...

    @abstractmethod
    async def _search_name(self, name: str) -> Iterable[DirectoryAccount]:
        """At least everyone `name_key` treats as this name, or raise. A cut-off result would make
        one of two namesakes look like the only one. Near matches are fine, they are dropped."""


class DirectoryWriter(UpnGuard, ABC):
    """Write access. Every change but one is idempotent by state: repeating it answers
    ALREADY_DONE. `revoke_sessions` answers APPLIED every time for a user who exists, because
    a new sign-in can happen between two calls.

    There is deliberately no way to delete a user. Implementations provide the `_` methods.
    Which changes are allowed is the policy engine's job, not this layer's.
    """

    async def create_user(self, upn: str, display_name: str) -> ChangeResult:
        """Always creates the account disabled. An existing account is left exactly as it is."""
        self._require_upn(upn)
        return await self._create_user(upn, display_name)

    async def set_usage_location(self, upn: str, location: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._set_usage_location(upn, location)

    async def add_group(self, upn: str, group: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._add_group(upn, group)

    async def remove_group(self, upn: str, group: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._remove_group(upn, group)

    async def assign_license(self, upn: str, sku: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._assign_license(upn, sku)

    async def remove_license(self, upn: str, sku: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._remove_license(upn, sku)

    async def disable_user(self, upn: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._disable_user(upn)

    async def revoke_sessions(self, upn: str) -> ChangeResult:
        self._require_upn(upn)
        return await self._revoke_sessions(upn)

    @abstractmethod
    async def _create_user(self, upn: str, display_name: str) -> ChangeResult: ...

    @abstractmethod
    async def _set_usage_location(self, upn: str, location: str) -> ChangeResult: ...

    @abstractmethod
    async def _add_group(self, upn: str, group: str) -> ChangeResult: ...

    @abstractmethod
    async def _remove_group(self, upn: str, group: str) -> ChangeResult: ...

    @abstractmethod
    async def _assign_license(self, upn: str, sku: str) -> ChangeResult: ...

    @abstractmethod
    async def _remove_license(self, upn: str, sku: str) -> ChangeResult: ...

    @abstractmethod
    async def _disable_user(self, upn: str) -> ChangeResult: ...

    @abstractmethod
    async def _revoke_sessions(self, upn: str) -> ChangeResult: ...


class DirectoryProvider(DirectoryReader, DirectoryWriter):
    """A directory that can be read and written, such as the fake and the real adapter."""


@dataclass(frozen=True)
class Directory:
    """The state to read, and a fresh writer. The executor asks for one per step of a plan. In dry
    run that writer is a wrapper that cannot write and remembers only what it simulated itself, so
    nothing leaks from one ticket into the next."""

    reader: DirectoryReader
    writer_for_plan: Callable[[], DirectoryWriter]
