# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The ranking formula, on documents small enough to check by hand."""

import math

from jml_mcp.retrieval.bm25 import Bm25


def test_one_matching_word_scores_as_the_formula_says() -> None:
    # Both documents have the average length, so the length correction is 1.
    first, second = Bm25([["a", "b"], ["c", "d"]]).scores(["a"])
    assert math.isclose(first, math.log(1 + 1.5 / 1.5) * 2.2 / 2.2)
    assert second == 0


def test_a_rare_word_counts_more_than_a_common_one() -> None:
    rare, common, _ = Bm25([["rare", "x"], ["common", "x"], ["common", "y"]]).scores(
        ["rare", "common"]
    )
    assert rare > common


def test_the_same_word_counts_more_in_a_shorter_document() -> None:
    short, long = Bm25([["a", "b"], ["a", "b", "c", "d", "e"]]).scores(["a"])
    assert short > long


def test_repeating_a_word_in_the_query_changes_nothing() -> None:
    ranking = Bm25([["a", "b"], ["b", "c"]])
    assert ranking.scores(["a", "a", "b"]) == ranking.scores(["b", "a"])


def test_an_unknown_word_or_no_word_scores_zero() -> None:
    ranking = Bm25([["a"], ["b"]])
    assert ranking.scores(["zzz"]) == ranking.scores([]) == [0, 0]
