import pytest

from jml_mcp.core.entities.policy import (
    PolicyDecision,
    PolicyMode,
    PolicySettings,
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


def test_policy_engine_is_abstract() -> None:
    with pytest.raises(TypeError):
        PolicyEngine()  # type: ignore[abstract]
