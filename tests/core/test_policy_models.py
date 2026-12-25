# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import time
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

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
        "PLAN_MISMATCH",
        "FORM_CHANGED",
        "UNKNOWN_STEP",
        "INVALID_UPN",
        "GROUP_NOT_ALLOWED",
        "DEPENDENCY_NOT_DONE",
        "ROLE_UNKNOWN",
        "GROUP_NOT_IN_ROLE",
        "LICENSE_NOT_ALLOWED",
        "LOCATION_NOT_ALLOWED",
        "TOPIC_NOT_ALLOWED",
        "INVALID_PARAMS",
        "KIND_NOT_IN_PLAN_TYPE",
        "TOO_EARLY",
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
        allowed_approvers=frozenset(),
        group_allowlist=frozenset(),
        upn_domain="test.example.com",
        hold_period_days=30,
        time_zone=ZoneInfo("Europe/Berlin"),
        leaver_cutoff=time(18),
    )
    assert settings.dry_run is True
    assert settings.approved_status == "Approved"


def test_settings_grant_no_role_by_default() -> None:
    settings = PolicySettings(
        allowed_approvers=frozenset(),
        group_allowlist=frozenset(),
        upn_domain="test.example.com",
        hold_period_days=30,
        time_zone=ZoneInfo("Europe/Berlin"),
        leaver_cutoff=time(18),
    )
    assert settings.role_grants == {}


def test_settings_allow_no_location_topic_or_licence_by_default() -> None:
    settings = PolicySettings(
        allowed_approvers=frozenset(),
        group_allowlist=frozenset(),
        upn_domain="test.example.com",
        hold_period_days=30,
        time_zone=ZoneInfo("Europe/Berlin"),
        leaver_cutoff=time(18),
    )
    assert settings.usage_locations == frozenset()
    assert settings.subtask_topics == frozenset()
    assert settings.licenses == frozenset()


def test_the_licences_are_the_ones_the_roles_grant() -> None:
    settings = PolicySettings(
        allowed_approvers=frozenset(),
        group_allowlist=frozenset(),
        upn_domain="test.example.com",
        hold_period_days=30,
        time_zone=ZoneInfo("Europe/Berlin"),
        leaver_cutoff=time(18),
        role_grants={
            "a": RoleGrant(groups=frozenset({"G"}), license="SKU-A"),
            "b": RoleGrant(groups=frozenset({"G"}), license="SKU-B"),
        },
    )
    assert settings.licenses == {"SKU-A", "SKU-B"}


def test_a_role_grant_holds_groups_and_a_licence() -> None:
    grant = RoleGrant(groups=frozenset({"GRP-A"}), license="SKU")
    assert grant.groups == {"GRP-A"} and grant.license == "SKU"


def test_policy_engine_is_abstract() -> None:
    with pytest.raises(TypeError):
        PolicyEngine()  # type: ignore[abstract]


@pytest.mark.parametrize("name", ["hold_period_days", "time_zone", "leaver_cutoff"])
def test_settings_need_every_timing_value_so_a_forgotten_one_cannot_mean_none(name: str) -> None:
    values = {
        "allowed_approvers": [],
        "group_allowlist": [],
        "upn_domain": "test.example.com",
        "hold_period_days": 30,
        "time_zone": "Europe/Berlin",
        "leaver_cutoff": "18:00",
    }
    PolicySettings.model_validate(values)
    del values[name]
    with pytest.raises(ValidationError, match=name):
        PolicySettings.model_validate(values)
