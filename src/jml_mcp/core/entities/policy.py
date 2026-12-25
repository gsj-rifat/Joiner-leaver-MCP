# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from enum import StrEnum
from zoneinfo import ZoneInfo

from pydantic import Field

from .base import FrozenModel
from .clock import WallTime


class ViolationCode(StrEnum):
    NOT_APPROVED = "NOT_APPROVED"
    APPROVER_NOT_ALLOWED = "APPROVER_NOT_ALLOWED"
    SELF_APPROVAL = "SELF_APPROVAL"
    HASH_MISMATCH = "HASH_MISMATCH"
    PLAN_MISMATCH = "PLAN_MISMATCH"
    FORM_CHANGED = "FORM_CHANGED"
    UNKNOWN_STEP = "UNKNOWN_STEP"
    INVALID_UPN = "INVALID_UPN"
    GROUP_NOT_ALLOWED = "GROUP_NOT_ALLOWED"
    DEPENDENCY_NOT_DONE = "DEPENDENCY_NOT_DONE"
    ROLE_UNKNOWN = "ROLE_UNKNOWN"
    GROUP_NOT_IN_ROLE = "GROUP_NOT_IN_ROLE"
    LICENSE_NOT_ALLOWED = "LICENSE_NOT_ALLOWED"
    LOCATION_NOT_ALLOWED = "LOCATION_NOT_ALLOWED"
    TOPIC_NOT_ALLOWED = "TOPIC_NOT_ALLOWED"
    INVALID_PARAMS = "INVALID_PARAMS"
    KIND_NOT_IN_PLAN_TYPE = "KIND_NOT_IN_PLAN_TYPE"
    TOO_EARLY = "TOO_EARLY"


class PolicyMode(StrEnum):
    DRY_RUN = "dry_run"
    LIVE = "live"


class Violation(FrozenModel):
    code: ViolationCode
    message: str
    step_id: str | None = None


class PolicyDecision(FrozenModel):
    """Outcome of a policy check. `allowed` is derived, so it never disagrees with `violations`."""

    mode: PolicyMode
    violations: tuple[Violation, ...] = ()

    @property
    def allowed(self) -> bool:
        return not self.violations


class RoleGrant(FrozenModel):
    """What one role may be given. A plan for that role may add these groups and nothing else."""

    groups: frozenset[str]
    license: str = Field(min_length=1)


class PolicySettings(FrozenModel):
    """Configuration the engine needs. Injected, so the core never reads the environment.

    `group_allowlist` is company wide and bounds removals. Additions are bound by the role.
    """

    allowed_approvers: frozenset[str]
    group_allowlist: frozenset[str]
    upn_domain: str = Field(min_length=1)
    # No defaults for the timing: a forgotten value must not mean no hold or a lockout at midnight.
    hold_period_days: int = Field(ge=0)
    time_zone: ZoneInfo
    leaver_cutoff: WallTime
    role_grants: dict[str, RoleGrant] = Field(default_factory=dict)
    usage_locations: frozenset[str] = frozenset()
    subtask_topics: frozenset[str] = frozenset()
    dry_run: bool = True
    approved_status: str = "Approved"

    @property
    def licenses(self) -> frozenset[str]:
        """Every licence some role grants. Nothing else can be assigned or removed."""
        return frozenset(grant.license for grant in self.role_grants.values())
