import pytest

from jml_mcp.core.entities.policy import (
    PolicyDecision,
    PolicyMode,
    PolicySettings,
    RoleGrant,
    Violation,
    ViolationCode,
)
from jml_mcp.core.interfaces.policy import PolicyEngine


def test_violation_codes_match_the_design() -> None:
    assert {code.value for code in ViolationCode} == {
        "NOT_APPROVED",
        "APPROVER_NOT_ALLOWED",
        "SELF_APPROVAL",
        "HASH_MISMATCH",
        "UNKNOWN_STEP",
        "INVALID_UPN",
        "GROUP_NOT_ALLOWED",
        "DEPENDENCY_NOT_DONE",
        "ROLE_UNKNOWN",
        "GROUP_NOT_IN_ROLE",
    }


def test_decision_without_violations_is_allowed() -> None:
    assert PolicyDecision(mode=PolicyMode.LIVE).allowed


def test_decision_with_a_violation_is_denied() -> None:
    violation = Violation(code=ViolationCode.NOT_APPROVED, message="ticket is not approved")
    decision = PolicyDecision(mode=PolicyMode.DRY_RUN, violations=(violation,))
    assert not decision.allowed
    assert decision.violations[0].step_id is None


def test_settings_default_to_dry_run() -> None:
    settings = PolicySettings(
        allowed_approvers=frozenset(), group_allowlist=frozenset(), upn_domain="test.example.com"
    )
    assert settings.dry_run is True
    assert settings.approved_status == "Approved"


def test_settings_grant_no_role_by_default() -> None:
    settings = PolicySettings(
        allowed_approvers=frozenset(), group_allowlist=frozenset(), upn_domain="test.example.com"
    )
    assert settings.role_grants == {}


def test_a_role_grant_holds_groups_and_a_licence() -> None:
    grant = RoleGrant(groups=frozenset({"GRP-A"}), license="SKU")
    assert grant.groups == {"GRP-A"} and grant.license == "SKU"


def test_policy_engine_is_abstract() -> None:
    with pytest.raises(TypeError):
        PolicyEngine()  # type: ignore[abstract]
