# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The interface checks the input, so no search implementation can skip it."""

import pytest

from jml_mcp.core.entities.runbook import Passage
from jml_mcp.core.interfaces.retriever import (
    MAX_QUERY_LENGTH,
    MAX_RESULTS,
    InvalidSearch,
    Retriever,
)


class Spy(Retriever):
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    async def _search(self, query: str, k: int) -> tuple[Passage, ...]:
        self.calls.append((query, k))
        return ()


@pytest.mark.parametrize("k", [1, MAX_RESULTS])
async def test_a_valid_search_reaches_the_implementation(k: int) -> None:
    spy = Spy()
    await spy.search("licence", k)
    assert spy.calls == [("licence", k)]


@pytest.mark.parametrize("k", [-1, 0, MAX_RESULTS + 1])
async def test_a_k_out_of_range_is_refused_before_the_search(k: int) -> None:
    spy = Spy()
    with pytest.raises(InvalidSearch, match="between 1 and 5"):
        await spy.search("licence", k)
    assert spy.calls == []


async def test_a_query_that_is_too_long_is_refused_without_echoing_it() -> None:
    spy = Spy()
    await spy.search("x" * MAX_QUERY_LENGTH, 1)
    with pytest.raises(InvalidSearch) as raised:
        await spy.search("x" * (MAX_QUERY_LENGTH + 1), 1)
    assert "xx" not in str(raised.value)
    assert len(spy.calls) == 1


@pytest.mark.parametrize("query", ["", "   ", "\n\t"])
async def test_a_blank_query_finds_nothing_and_is_not_an_error(query: str) -> None:
    spy = Spy()
    assert await spy.search(query, 3) == ()
    assert spy.calls == []
