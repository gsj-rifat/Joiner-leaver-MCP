# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

from jml_mcp.core.entities.runbook import Passage
from jml_mcp.core.logic.runbook_sections import check_runbooks, split_runbook


def load_runbooks(folder: Path) -> list[Passage]:
    """Read once at startup, so this is deliberately synchronous. Fails if a citation could not
    be trusted."""
    passages = [
        passage
        for file in sorted(folder.glob("*.md"))
        for passage in split_runbook(file.name, file.read_text(encoding="utf-8"))
    ]
    check_runbooks(passages)
    return passages
