# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix
from jml_mcp.core.entities.policy import PolicySettings, RoleGrant


class ConfigError(ValueError):
    """The configuration is unsafe or inconsistent. Raised at startup, so the server never runs."""


def build_policy_settings(
    matrix: RoleMatrix, policy: OrgPolicy, dry_run: bool = True
) -> PolicySettings:
    """Derive engine settings: the allowlist is the union of the roles, each role keeps its row."""
    allowlist = matrix.group_allowlist
    clash = allowlist & set(policy.never_assignable)
    if clash:
        raise ConfigError(f"never-assignable groups appear in the role matrix: {sorted(clash)}")
    return PolicySettings(
        allowed_approvers=frozenset(policy.allowed_approvers),
        group_allowlist=allowlist,
        role_grants={
            name: RoleGrant(groups=frozenset(role.groups), license=role.license)
            for name, role in matrix.roles.items()
        },
        usage_locations=frozenset({policy.usage_location}),
        subtask_topics=frozenset(policy.subtask_topics),
        upn_domain=policy.upn_domain,
        hold_period_days=policy.hold_period_days,
        time_zone=policy.time_zone,
        leaver_cutoff=policy.leaver_cutoff,
        dry_run=dry_run,
        approved_status=policy.approved_status,
    )
