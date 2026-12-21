# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod

from jml_mcp.core.entities.runbook import Passage

MAX_RESULTS = 5
MAX_QUERY_LENGTH = 2000


class RetrieverError(Exception):
    """The runbooks could not be searched. The message may hold details, so never pass it on."""


class InvalidSearch(RetrieverError):
    """The input is not allowed. The message says what is, and never repeats the query."""


class Retriever(ABC):
    """Finds runbook passages for a question. The base class checks the input for all of them.

    The text helps to explain a plan. No role, group or approval may ever be read from it.
    """

    async def search(self, query: str, k: int) -> tuple[Passage, ...]:
        """At most `k` passages, best first, each citation once. Nothing found is no error."""
        if not 1 <= k <= MAX_RESULTS:
            raise InvalidSearch(f"k must be between 1 and {MAX_RESULTS}")
        if len(query) > MAX_QUERY_LENGTH:
            raise InvalidSearch(f"the query may have at most {MAX_QUERY_LENGTH} characters")
        if not query.strip():
            return ()
        return await self._search(query, k)

    @abstractmethod
    async def _search(self, query: str, k: int) -> tuple[Passage, ...]:
        """Search with a checked query and `k`. Raises `RetrieverError` if it cannot."""
