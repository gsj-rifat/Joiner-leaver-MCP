from enum import StrEnum

from pydantic import Field

from .base import FrozenModel


class DirectoryAccount(FrozenModel):
    """One user as the directory holds them. Names, not ids: the real adapter maps the ids."""

    upn: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    enabled: bool = True
    usage_location: str | None = None
    groups: frozenset[str] = frozenset()
    licenses: frozenset[str] = frozenset()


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
