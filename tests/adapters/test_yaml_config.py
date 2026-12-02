from pathlib import Path

import pytest
from pydantic import ValidationError

from jml_mcp.adapters.files.yaml_config import (
    load_org_policy,
    load_role_matrix,
    load_tickets,
)
from jml_mcp.core.logic.settings_builder import build_policy_settings

CONFIG = Path(__file__).resolve().parents[2] / "config"


def test_role_matrix_has_the_expected_roles() -> None:
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    assert set(matrix.roles) == {
        "accounting",
        "sales",
        "it_support",
        "warehouse",
        "management",
        "external_contractor",
    }


def test_every_employee_role_gets_all_staff_and_a_licence() -> None:
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    for key, role in matrix.roles.items():
        assert role.license.startswith("M365_BUSINESS_"), key
        if key != "external_contractor":
            assert "GRP-All-Staff" in role.groups, key


def test_only_the_contractor_needs_an_end_date() -> None:
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    needs_end = {key for key, role in matrix.roles.items() if role.requires_end_date}
    assert needs_end == {"external_contractor"}


def test_every_role_has_names_in_both_languages() -> None:
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    for key, role in matrix.roles.items():
        assert set(role.names) == {"de", "en"}, key


def test_real_config_builds_safe_settings() -> None:
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    policy = load_org_policy(CONFIG / "policy.yaml")
    settings = build_policy_settings(matrix, policy)
    assert settings.dry_run is True
    assert settings.upn_domain == "test.example.com"
    assert settings.allowed_approvers == {"acc-albrecht", "acc-vogel"}
    assert all(group.startswith("GRP-") for group in settings.group_allowlist)
    assert not settings.group_allowlist & set(policy.never_assignable)
    assert "GRP-IT-Admins" in policy.never_assignable
    assert settings.usage_locations == {"DE"}
    assert settings.subtask_topics == {"hardware", "device_return", "mailbox_handover"}
    assert settings.licenses == {
        "M365_BUSINESS_BASIC",
        "M365_BUSINESS_STANDARD",
        "M365_BUSINESS_PREMIUM",
    }


def test_unknown_config_fields_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text(
        "upn_domain: test.example.com\nusage_location: DE\nallowed_approvers: [a]\n"
        "hold_period_days: 30\nsubtask_topics: [hardware]\nsuper_admin: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_org_policy(path)


def test_yaml_is_read_with_safe_load(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text("!!python/object/apply:os.getcwd []\n", encoding="utf-8")
    with pytest.raises(Exception, match="python/object"):
        load_org_policy(path)


def test_demo_tickets_load_and_have_unique_keys() -> None:
    tickets = load_tickets(CONFIG / "demo_tickets.yaml")
    keys = [ticket.issue_key for ticket in tickets]
    assert keys == ["HR-101", "HR-102", "HR-103"]
    assert all(ticket.created.tzinfo is not None for ticket in tickets)


def test_a_ticket_file_with_an_unknown_field_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "tickets.yaml"
    path.write_text(
        "- issue_key: HR-1\n  summary: s\n  description: d\n  status: Open\n"
        "  reporter_id: r\n  created: 2026-12-01T08:00:00+00:00\n  approved: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_tickets(path)
