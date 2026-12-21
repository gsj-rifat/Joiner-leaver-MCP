# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import time
from zoneinfo import ZoneInfo

import pytest

from jml_mcp.core.entities.config import OrgPolicy, Role, RoleMatrix
from jml_mcp.core.logic.settings_builder import ConfigError, build_policy_settings


def make_role(*groups: str) -> Role:
    return Role(names={"de": "x", "en": "x"}, aliases=(), groups=groups, license="SKU")


def make_policy(**overrides: object) -> OrgPolicy:
    fields: dict[str, object] = {
        "upn_domain": "test.example.com",
        "usage_location": "DE",
        "allowed_approvers": ("acc-1", "acc-2"),
        "hold_period_days": 30,
        "time_zone": "Europe/Berlin",
        "leaver_cutoff": "18:00",
        "subtask_topics": ("hardware", "mailbox_handover"),
    }
    return OrgPolicy.model_validate(fields | overrides)


def make_matrix() -> RoleMatrix:
    roles = {"a": make_role("GRP-A", "GRP-All"), "b": make_role("GRP-B", "GRP-All")}
    return RoleMatrix(company="Test GmbH", roles=roles)


def test_group_allowlist_is_the_union_of_role_groups() -> None:
    assert make_matrix().group_allowlist == {"GRP-A", "GRP-B", "GRP-All"}


def test_settings_carry_policy_values() -> None:
    settings = build_policy_settings(make_matrix(), make_policy())
    assert settings.allowed_approvers == {"acc-1", "acc-2"}
    assert settings.group_allowlist == {"GRP-A", "GRP-B", "GRP-All"}
    assert settings.upn_domain == "test.example.com"
    assert settings.approved_status == "Approved"
    assert settings.hold_period_days == 30
    assert settings.time_zone == ZoneInfo("Europe/Berlin")
    assert settings.leaver_cutoff == time(18)


def test_settings_grant_each_role_exactly_its_own_groups_and_licence() -> None:
    grants = build_policy_settings(make_matrix(), make_policy()).role_grants
    assert set(grants) == {"a", "b"}
    assert grants["a"].groups == {"GRP-A", "GRP-All"}
    assert grants["b"].groups == {"GRP-B", "GRP-All"}
    assert grants["a"].license == "SKU"


def test_settings_carry_the_location_the_topics_and_the_licences() -> None:
    settings = build_policy_settings(make_matrix(), make_policy())
    assert settings.usage_locations == {"DE"}
    assert settings.subtask_topics == {"hardware", "mailbox_handover"}
    assert settings.licenses == {"SKU"}


@pytest.mark.parametrize(
    ("name", "value"),
    [("time_zone", "Europe/Nowhere"), ("time_zone", ""), ("leaver_cutoff", 1080)],
)
def test_a_wrong_time_setting_stops_the_start(name: str, value: object) -> None:
    with pytest.raises(ValueError, match=name):
        make_policy(**{name: value})


def test_a_policy_without_sub_task_topics_is_rejected() -> None:
    with pytest.raises(ValueError, match="subtask_topics"):
        make_policy(subtask_topics=())


def test_settings_default_to_dry_run_and_can_go_live_explicitly() -> None:
    assert build_policy_settings(make_matrix(), make_policy()).dry_run is True
    assert build_policy_settings(make_matrix(), make_policy(), dry_run=False).dry_run is False


def test_a_never_assignable_group_inside_a_role_fails_fast() -> None:
    policy = make_policy(never_assignable=("GRP-B",))
    with pytest.raises(ConfigError, match="GRP-B"):
        build_policy_settings(make_matrix(), policy)


def test_aliases_must_be_unique_across_roles() -> None:
    role_a = Role(names={}, aliases=("Lager",), groups=("G",), license="SKU")
    role_b = Role(names={}, aliases=("lager",), groups=("G",), license="SKU")
    with pytest.raises(ValueError, match="alias"):
        RoleMatrix(company="Test GmbH", roles={"a": role_a, "b": role_b})


def test_a_role_needs_at_least_one_group() -> None:
    with pytest.raises(ValueError, match="groups"):
        make_role()
