# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The demo tickets go through the real rules, roles and directory without a question."""

from pathlib import Path

import pytest

from jml_mcp.adapters.files.yaml_config import load_org_policy, load_role_matrix
from jml_mcp.core.entities.subject import Joiner, Leaver
from jml_mcp.core.logic.joiner_rules import resolve_joiner
from jml_mcp.core.logic.leaver_rules import resolve_leaver
from jml_mcp.core.logic.person_name import account_upn
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_directory, build_ticket_provider

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
SETTINGS = Settings(_env_file=None, config_dir=CONFIG_DIR)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    ("key", "upn", "role"),
    [("HR-101", "lena.wagner", "accounting"), ("HR-103", "sam.fischer", "it_support")],
)
async def test_the_demo_joiners_are_planned_for_the_role_in_the_field(
    key: str, upn: str, role: str
) -> None:
    fields = (await build_ticket_provider(SETTINGS).get_ticket(key)).fields
    matrix = load_role_matrix(CONFIG_DIR / "roles.yaml")
    domain = load_org_policy(CONFIG_DIR / "policy.yaml").upn_domain
    name = account_upn(fields.person_name or "", domain)
    assert name == f"{upn}@{domain}"
    existing = await build_directory(SETTINGS).reader.get_account(name)
    joiner = resolve_joiner(fields, matrix, domain, existing)
    assert isinstance(joiner, Joiner) and (joiner.upn, joiner.role) == (name, role)


async def test_the_demo_leaver_is_found_in_the_demo_directory() -> None:
    fields = (await build_ticket_provider(SETTINGS).get_ticket("HR-102")).fields
    matches = await build_directory(SETTINGS).reader.find_by_name(fields.person_name or "")
    leaver = resolve_leaver(fields, load_role_matrix(CONFIG_DIR / "roles.yaml"), matches)
    assert isinstance(leaver, Leaver) and leaver.account.upn.startswith("felix.neumann@")
