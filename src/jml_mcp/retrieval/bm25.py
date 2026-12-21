# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""BM25: a shared word counts more if it is rare, and more in a short text than in a long one."""

import math
from collections import Counter
from collections.abc import Iterable, Sequence

# The usual starting values. They were not tuned.
_SATURATION = 1.2  # how much a repeated word still adds
_LENGTH = 0.75  # how much a long text is marked down


class Bm25:
    def __init__(self, documents: Sequence[Sequence[str]]) -> None:
        self._counts = [Counter(document) for document in documents]
        lengths = [len(document) for document in documents]
        average = (sum(lengths) / len(lengths) if lengths else 0) or 1
        self._norms = [
            _SATURATION * (1 - _LENGTH + _LENGTH * length / average) for length in lengths
        ]
        containing = Counter(term for counts in self._counts for term in counts)
        total = len(documents)
        self._weights = {
            term: math.log(1 + (total - n + 0.5) / (n + 0.5)) for term, n in containing.items()
        }

    def scores(self, query: Iterable[str]) -> list[float]:
        """One score per document, 0 if it shares no word with the query."""
        # Sorted, because adding floats in another order can change the last digit and a tie.
        terms = sorted(set(query) & self._weights.keys())
        return [
            sum(
                self._weights[term] * counts[term] * (_SATURATION + 1) / (counts[term] + norm)
                for term in terms
            )
            for counts, norm in zip(self._counts, self._norms, strict=True)
        ]
