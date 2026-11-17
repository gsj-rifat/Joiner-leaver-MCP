from enum import StrEnum

from pydantic import Field

from .base import FrozenModel


class ViolationCode(StrEnum):
    NOT_APPROVED = "NOT_APPROVED"
    APPROVER_NOT_ALLOWED = "APPROVER_NOT_ALLOWED"
    SELF_APPROVAL = "SELF_APPROVAL"
    HASH_MISMATCH = "HASH_MISMATCH"
    UNKNOWN_STEP = "UNKNOWN_STEP"
    INVALID_UPN = "INVALID_UPN"
    GROUP_NOT_ALLOWED = "GROUP_NOT_ALLOWED"
    DEPENDENCY_NOT_DONE = "DEPENDENCY_NOT_DONE"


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


class PolicySettings(FrozenModel):
    """Configuration the engine needs. Injected, so the core never reads the environment."""

    allowed_approvers: frozenset[str]
    group_allowlist: frozenset[str]
    upn_domain: str = Field(min_length=1)
    dry_run: bool = True
    approved_status: str = "Approved"
