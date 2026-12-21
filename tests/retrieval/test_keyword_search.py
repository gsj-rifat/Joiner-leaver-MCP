# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Keyword search over the real runbooks."""

from pathlib import Path

import pytest

from jml_mcp.adapters.files.runbooks import load_runbooks
from jml_mcp.retrieval.keyword_search import KeywordRetriever

RUNBOOKS = Path(__file__).resolve().parents[2] / "docs" / "runbooks"
PASSAGES = load_runbooks(RUNBOOKS)
SEARCH = KeywordRetriever(PASSAGES)


@pytest.mark.parametrize(
    ("query", "citation", "language"),
    [
        ("Karenzzeit", "offboarding#hold-period", "de"),
        ("hold period", "offboarding#hold-period", "en"),
        ("Geraeterueckgabe", "offboarding#device-return", "de"),
        ("Laptoprückgabe", "offboarding#device-return", "de"),
        ("wer darf freigeben", "approvals#who-approves", "de"),
        ("password reset", "special-cases#out-of-scope", "en"),
        ("GRP-CRM-Users", "onboarding#role-sales", None),
    ],
)
async def test_the_best_passage_answers_the_question(
    query: str, citation: str, language: str | None
) -> None:
    best = (await SEARCH.search(query, 1))[0]
    assert best.citation == citation
    assert language in (None, best.language)


async def test_a_section_comes_once_although_both_languages_match() -> None:
    found = await SEARCH.search("Onboarding Offboarding Laptop Headset Jira Plan", 5)
    citations = [passage.citation for passage in found]
    assert len(citations) == len(set(citations)) == 5


async def test_fewer_matches_than_k_are_not_filled_up() -> None:
    assert len(await SEARCH.search("Geräterückgabe", 5)) < 5


@pytest.mark.parametrize("query", ["???", "der die und", "please the and", "Kantine Speiseplan"])
async def test_a_query_without_a_matching_word_finds_nothing(query: str) -> None:
    assert await SEARCH.search(query, 5) == ()


async def test_the_order_does_not_depend_on_the_order_of_files_or_words() -> None:
    other = KeywordRetriever(list(reversed(PASSAGES)))
    one = await SEARCH.search("laptop headset licence", 5)
    two = await other.search("licence headset laptop", 5)
    assert one == two


async def test_the_address_of_a_link_is_not_searchable() -> None:
    """Otherwise every section that links to a runbook would match its file name."""
    found = await SEARCH.search("md", 5)
    assert found == ()


async def test_the_passage_is_the_untouched_text_of_the_file() -> None:
    best = (await SEARCH.search("hold period", 1))[0]
    assert best.text in (RUNBOOKS / best.file).read_text("utf-8")
