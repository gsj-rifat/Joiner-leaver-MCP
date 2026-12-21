# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import json
from pathlib import Path

from jml_mcp.core.entities.base import FrozenModel


class DirectoryUser(FrozenModel):
    """One person in the synthetic directory. Groups and licence follow from the role."""

    upn: str
    display_name: str
    role: str
    account_id: str | None = None  # Jira account id, only for people who open requests


def load_directory(path: Path) -> dict[str, DirectoryUser]:
    users = [DirectoryUser.model_validate(item) for item in json.loads(path.read_text("utf-8"))]
    return {user.upn: user for user in users}
