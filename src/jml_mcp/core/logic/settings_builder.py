from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix
from jml_mcp.core.entities.policy import PolicySettings


class ConfigError(ValueError):
    """The configuration is unsafe or inconsistent. Raised at startup, so the server never runs."""


def build_policy_settings(
    matrix: RoleMatrix, policy: OrgPolicy, dry_run: bool = True
) -> PolicySettings:
    """Derive engine settings. The group allowlist is exactly what the role matrix grants."""
    allowlist = matrix.group_allowlist
    clash = allowlist & set(policy.never_assignable)
    if clash:
        raise ConfigError(f"never-assignable groups appear in the role matrix: {sorted(clash)}")
    return PolicySettings(
        allowed_approvers=frozenset(policy.allowed_approvers),
        group_allowlist=allowlist,
        upn_domain=policy.upn_domain,
        dry_run=dry_run,
        approved_status=policy.approved_status,
    )
