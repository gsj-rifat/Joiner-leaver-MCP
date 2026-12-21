# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from enum import StrEnum

from pydantic import Field, computed_field, field_serializer

from .base import FrozenModel


class DirectoryAccount(FrozenModel):
    """One user as the directory holds them. Names, not ids: the real adapter maps the ids."""

    upn: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    enabled: bool = True
    usage_location: str | None = None
    groups: frozenset[str] = frozenset()
    licenses: frozenset[str] = frozenset()

    @field_serializer("groups", "licenses")
    def _dump_sorted(self, value: frozenset[str]) -> list[str]:
        """A set has no order, so without this the same state could read differently each time."""
        return sorted(value)


class UserCheck(FrozenModel):
    """What the directory holds for one UPN. A user who does not exist is an answer, not an error.
    `exists` is derived, so it never disagrees with `account`."""

    account: DirectoryAccount | None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def exists(self) -> bool:
        return self.account is not None


class ChangeOutcome(StrEnum):
    APPLIED = "applied"  # the directory was changed
    ALREADY_DONE = "already_done"  # it was in the wanted state, so nothing changed
    SIMULATED = "simulated"  # dry run: nothing was changed and nothing will be


class ChangeResult(FrozenModel):
    outcome: ChangeOutcome
    detail: str = ""


class PlannedChange(FrozenModel):
    """What a dry run was asked to do. The argument is the group, licence, location or name."""

    action: str
    upn: str
    argument: str | None = None


class DirectorySeed(FrozenModel):
    """One person of the synthetic demo directory. Groups and licence follow from the role."""

    upn: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    role: str = Field(min_length=1)
