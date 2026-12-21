# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The hit rate must be computed right, and be shown next to an answer that never looks."""

import json
from collections import Counter
from pathlib import Path

import pytest

from evals.retrieval import Lookup, best_fixed_answer, load_questions, score, ticket_lookups
from evals.run_evals import load_cases
from evals.run_retrieval import main

LOOKUPS = [
    Lookup(query="one", language="de", expected=("a#1", "a#2")),
    Lookup(query="two", language="de", expected=("a#1",)),
    Lookup(query="three", language="de", expected=("a#3",)),
]


def test_the_three_numbers_by_hand() -> None:
    result = score(LOOKUPS, [("a#1", "b#9"), ("b#9", "a#1"), ()], k=2)
    assert (result.cases, result.hits) == (3, 2)
    assert result.found == pytest.approx((1 / 2 + 1 + 0) / 3, abs=1e-4)
    # a#1 is found 2 of 2 times, a#2 and a#3 never.
    assert result.per_section == pytest.approx((1 + 0 + 0) / 3, abs=1e-4)


def test_only_the_first_k_answers_count() -> None:
    answers = [("b#9", "a#1"), ("b#9", "a#1"), ("a#3",)]
    assert score(LOOKUPS, answers, k=1).hits == 1
    assert score(LOOKUPS, answers, k=2).hits == 3


def test_the_fixed_answer_is_what_is_expected_most_often() -> None:
    assert best_fixed_answer(LOOKUPS, 2) == ("a#1", "a#2")


def test_ticket_lookups_use_the_text_and_add_the_form_only_when_asked() -> None:
    cases = load_cases("dev")
    plain, with_form = ticket_lookups(cases, form=False), ticket_lookups(cases, form=True)
    assert len(plain) == len(with_form) == 58
    first = cases[0]
    assert plain[0].query == f"{first.ticket.summary}\n{first.ticket.description}"
    assert with_form[0].query == f"{plain[0].query}\njoiner it support"
    assert plain[0].expected == first.expected_citations


def test_there_is_one_question_per_section_and_language() -> None:
    questions = load_questions()
    expected = {(citation, q.language) for q in questions for citation in q.expected}
    assert len(questions) == len(expected) == 36
    assert Counter(q.language for q in questions) == {"de": 18, "en": 18}


def test_the_command_reports_both_languages_and_the_fixed_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "retrieval.json"
    assert main(["--out", str(out)]) == 0
    text = capsys.readouterr().out
    assert "Split: dev" in text and "fixed answer" in text
    saved = json.loads(out.read_text("utf-8"))
    assert saved["split"] == "dev"
    assert {(row["language"], row["k"]) for row in saved["rows"]} == {
        (lang, k) for lang in ("de", "en") for k in (1, 3, 5)
    }
    assert {row["source"] for row in saved["rows"]} == {
        "tickets",
        "tickets, fixed answer",
        "tickets with form",
        "questions",
        "questions, fixed answer",
    }
    tickets = [r for r in saved["rows"] if r["source"] == "tickets" and r["k"] == 3]
    assert {row["language"]: row["cases"] for row in tickets} == {"de": 28, "en": 30}
