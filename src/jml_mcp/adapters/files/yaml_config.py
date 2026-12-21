# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path
from typing import Any

import yaml
from pydantic import TypeAdapter

from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix
from jml_mcp.core.entities.directory import DirectorySeed
from jml_mcp.core.entities.ticket import Ticket


def _read(path: Path) -> Any:
    """Read once at startup, so this is deliberately synchronous. `safe_load` only."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_role_matrix(path: Path) -> RoleMatrix:
    return RoleMatrix.model_validate(_read(path))


def load_org_policy(path: Path) -> OrgPolicy:
    return OrgPolicy.model_validate(_read(path))


def load_tickets(path: Path) -> list[Ticket]:
    return TypeAdapter(list[Ticket]).validate_python(_read(path))


def load_directory_seed(path: Path) -> list[DirectorySeed]:
    return TypeAdapter(list[DirectorySeed]).validate_python(_read(path))
