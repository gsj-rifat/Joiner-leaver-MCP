# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from typing import Self
from zoneinfo import ZoneInfo

from pydantic import Field, model_validator

from .base import FrozenModel
from .clock import WallTime


class Role(FrozenModel):
    """What one job role gets. Group names are the allowlist: nothing else is assignable."""

    names: dict[str, str]
    aliases: tuple[str, ...]
    groups: tuple[str, ...] = Field(min_length=1)
    license: str = Field(min_length=1)
    hardware: tuple[str, ...] = ()
    requires_end_date: bool = False


class RoleMatrix(FrozenModel):
    company: str
    roles: dict[str, Role]

    @model_validator(mode="after")
    def _aliases_are_unique(self) -> Self:
        seen: dict[str, str] = {}
        for key, role in self.roles.items():
            for alias in role.aliases:
                owner = seen.setdefault(alias.casefold(), key)
                if owner != key:
                    raise ValueError(f"alias {alias!r} belongs to both {owner} and {key}")
        return self

    @property
    def group_allowlist(self) -> frozenset[str]:
        return frozenset(group for role in self.roles.values() for group in role.groups)


class OrgPolicy(FrozenModel):
    """Company-wide policy values. Approvers are Jira account ids (synthetic here)."""

    upn_domain: str = Field(min_length=1)
    usage_location: str = Field(min_length=2, max_length=2)
    approved_status: str = "Approved"
    allowed_approvers: tuple[str, ...] = Field(min_length=1)
    hold_period_days: int = Field(ge=0)
    time_zone: ZoneInfo
    leaver_cutoff: WallTime
    subtask_topics: tuple[str, ...] = Field(min_length=1)
    never_assignable: tuple[str, ...] = ()
