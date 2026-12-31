# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

from jml_mcp.adapters.files.yaml_config import load_role_matrix
from jml_mcp.infrastructure.prompts import read_ticket_prompt

MATRIX = load_role_matrix(Path("config/roles.yaml"))
PROMPT = read_ticket_prompt(MATRIX)


def test_the_model_learns_every_name_of_every_role() -> None:
    for key, role in MATRIX.roles.items():
        line = next(line for line in PROMPT.splitlines() if line.startswith(f"- {key}: "))
        for name in (*role.names.values(), *role.aliases):
            assert name.casefold() in line.casefold()


def test_a_name_is_listed_once_whatever_its_case() -> None:
    line = next(line for line in PROMPT.splitlines() if line.startswith("- accounting: "))
    names = [name.casefold() for name in line.removeprefix("- accounting: ").split(", ")]
    assert len(names) == len(set(names))


def test_the_model_learns_no_group_no_licence_and_no_hardware() -> None:
    """It compares names. What a role gets is decided by the server and is not its business."""
    for role in MATRIX.roles.values():
        for secret in (*role.groups, role.license, *role.hardware):
            assert secret not in PROMPT
