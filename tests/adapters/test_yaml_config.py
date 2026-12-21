# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import time
from pathlib import Path

import pytest
from pydantic import ValidationError

from evals.directory import load_directory
from jml_mcp.adapters.files.yaml_config import (
    load_directory_seed,
    load_org_policy,
    load_role_matrix,
    load_tickets,
)
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.settings_builder import build_policy_settings

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"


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
    assert (settings.time_zone.key, settings.leaver_cutoff) == ("Europe/Berlin", time(18))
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
        "hold_period_days: 30\ntime_zone: Europe/Berlin\nleaver_cutoff: '18:00'\n"
        "subtask_topics: [hardware]\nsuper_admin: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="super_admin"):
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


def test_demo_tickets_fill_in_fields_that_fit_the_demo_company() -> None:
    """So a local run shows a plan, not only questions about missing or unknown people."""
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    people = {s.display_name: s.role for s in load_directory_seed(CONFIG / "demo_directory.yaml")}
    types = []
    for ticket in load_tickets(CONFIG / "demo_tickets.yaml"):
        fields = ticket.fields
        assert fields.person_name is not None and fields.person_name in ticket.summary
        assert fields.role in matrix.roles
        if fields.request_type is RequestType.JOINER:
            assert fields.person_name not in people and fields.start_date is not None
        else:
            assert people[fields.person_name] == fields.role and fields.end_date is not None
        types.append(fields.request_type)
    assert types == [RequestType.JOINER, RequestType.LEAVER, RequestType.JOINER]


def test_demo_directory_has_every_person_of_the_eval_directory() -> None:
    seeds = {seed.upn: seed for seed in load_directory_seed(CONFIG / "demo_directory.yaml")}
    assert len(seeds) == len(load_directory_seed(CONFIG / "demo_directory.yaml"))
    for upn, person in load_directory(ROOT / "evals" / "data" / "directory.json").items():
        assert upn in seeds, upn
        assert (seeds[upn].display_name, seeds[upn].role) == (person.display_name, person.role)


def test_demo_directory_builds_accounts_for_the_real_role_matrix() -> None:
    matrix = load_role_matrix(CONFIG / "roles.yaml")
    policy = load_org_policy(CONFIG / "policy.yaml")
    seeds = load_directory_seed(CONFIG / "demo_directory.yaml")
    accounts = build_accounts(seeds, matrix, policy.usage_location)
    assert len(accounts) == len(seeds)
    assert all(a.upn.endswith("@" + policy.upn_domain) for a in accounts)


def test_a_directory_file_with_an_unknown_field_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "directory.yaml"
    path.write_text(
        "- upn: a@test.example.com\n  display_name: A\n  role: sales\n  is_admin: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_directory_seed(path)


def test_a_ticket_file_with_an_unknown_field_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "tickets.yaml"
    path.write_text(
        "- issue_key: HR-1\n  summary: s\n  description: d\n  status: Open\n"
        "  reporter_id: r\n  created: 2026-12-01T08:00:00+00:00\n  approved: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_tickets(path)
