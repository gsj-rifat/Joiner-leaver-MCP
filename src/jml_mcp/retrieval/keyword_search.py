# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Keyword search over the runbooks, the first stage of ADR-017."""

import re
from collections.abc import Sequence

from jml_mcp.core.entities.runbook import Passage
from jml_mcp.core.interfaces.retriever import Retriever
from jml_mcp.retrieval.bm25 import Bm25
from jml_mcp.retrieval.words import WordIndex

_LINK_TARGET = re.compile(r"\]\([^)]*\)")
_HEADING_WEIGHT = 3  # tuned on the dev split


def _searchable(passage: Passage) -> str:
    """The title once and the heading three times. The address behind a link is no content."""
    text = _LINK_TARGET.sub("]", passage.text)
    return " ".join([passage.title, *[passage.heading] * _HEADING_WEIGHT, text])


class KeywordRetriever(Retriever):
    """Searches German and English and returns each section once, in the better matching one."""

    def __init__(self, passages: Sequence[Passage]) -> None:
        texts = {
            passage: _searchable(passage)
            for passage in sorted(passages, key=lambda p: (p.language, p.citation))
        }
        self._words = WordIndex(texts.values())
        self._rankings = []
        # Each language is ranked on its own, because a word that is rare in one is not in both.
        for language in ("de", "en"):
            own = [passage for passage in texts if passage.language == language]
            self._rankings.append((own, Bm25([self._words.terms(texts[p]) for p in own])))

    async def _search(self, query: str, k: int) -> tuple[Passage, ...]:
        terms = self._words.terms(query)
        best: dict[str, tuple[float, Passage]] = {}
        for passages, ranking in self._rankings:
            for passage, score in zip(passages, ranking.scores(terms), strict=True):
                if score > best.get(passage.citation, (0.0, None))[0]:
                    best[passage.citation] = (score, passage)
        ranked = sorted(best.values(), key=lambda found: (-found[0], found[1].citation))
        return tuple(passage for _, passage in ranked[:k])
