from pathlib import Path
from typing import Any

import yaml

from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix


def _read(path: Path) -> Any:
    """Read once at startup, so this is deliberately synchronous. `safe_load` only."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_role_matrix(path: Path) -> RoleMatrix:
    return RoleMatrix.model_validate(_read(path))


def load_org_policy(path: Path) -> OrgPolicy:
    return OrgPolicy.model_validate(_read(path))
