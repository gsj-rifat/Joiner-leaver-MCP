# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""`search_runbook`: thin, read-only, and out of reach of the code that decides."""

import ast
from pathlib import Path

import pytest
from fastmcp.exceptions import ToolError

from jml_mcp.core.entities.runbook import Passage
from jml_mcp.core.interfaces.retriever import MAX_QUERY_LENGTH, Retriever, RetrieverError
from jml_mcp.tools.read import search_runbook

SRC = Path(__file__).resolve().parents[2] / "src" / "jml_mcp"
PASSAGE = Passage(
    citation="offboarding#hold-period",
    file="offboarding.en.md",
    language="en",
    title="Offboarding runbook",
    heading="Hold period",
    text="The licence stays assigned for 30 days.",
)
# Everything that may know the search. A plan or an approval must never depend on runbook text.
MAY_USE_THE_SEARCH = {
    "core/interfaces/retriever.py",
    "infrastructure/container.py",
    "retrieval/keyword_search.py",
    "server.py",
    "tools/errors.py",
    "tools/read.py",
}


class Fixed(Retriever):
    def __init__(self, error: Exception | None = None) -> None:
        self._error = error

    async def _search(self, query: str, k: int) -> tuple[Passage, ...]:
        if self._error:
            raise self._error
        return (PASSAGE,)


async def test_the_answer_holds_the_passages_with_their_citation() -> None:
    answer = await search_runbook(Fixed(), "hold period", 3)
    assert answer.passages == (PASSAGE,)


async def test_nothing_found_is_an_empty_answer_not_an_error() -> None:
    assert (await search_runbook(Fixed(), "  ", 3)).passages == ()


async def test_a_bad_input_says_what_is_allowed() -> None:
    with pytest.raises(ToolError, match="between 1 and 5"):
        await search_runbook(Fixed(), "hold period", 6)
    with pytest.raises(ToolError, match=str(MAX_QUERY_LENGTH)):
        await search_runbook(Fixed(), "x" * (MAX_QUERY_LENGTH + 1), 3)


async def test_a_failed_search_is_an_error_and_does_not_leak_its_details() -> None:
    with pytest.raises(ToolError, match="could not be searched") as raised:
        await search_runbook(Fixed(RetrieverError("C:/secret/path")), "hold period", 3)
    assert "secret" not in str(raised.value)


def _imports(file: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(file.read_text("utf-8"))):
        if isinstance(node, ast.ImportFrom):
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


def _users_of(*parts: str) -> set[str]:
    return {
        file.relative_to(SRC).as_posix()
        for file in SRC.rglob("*.py")
        if any(part in name for name in _imports(file) for part in parts)
    }


def test_no_code_that_decides_can_reach_the_runbook_search() -> None:
    users = _users_of("interfaces.retriever", "jml_mcp.retrieval")
    assert users <= MAY_USE_THE_SEARCH
    assert "tools/read.py" in users  # the check does find imports


def test_only_the_container_picks_the_search() -> None:
    outside = {name for name in _users_of("jml_mcp.retrieval") if not name.startswith("retrieval/")}
    assert outside == {"infrastructure/container.py"}
