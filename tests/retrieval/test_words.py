# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""How German and English words are made comparable."""

import unicodedata

import pytest

from jml_mcp.retrieval.words import WordIndex, plain_words

INDEX = WordIndex(["Rückgabe der Geräte, Lizenz, Buchhaltung, licence, accounts, phone"])


def test_filler_words_and_single_characters_carry_no_meaning() -> None:
    assert plain_words("Bitte die Lizenz für a user and the IT") == ["lizenz", "user"]


@pytest.mark.parametrize(
    "spelling",
    ["Geräte", "GERÄTE", "Geraete", unicodedata.normalize("NFD", "Geräte")],
    ids=["umlaut", "upper", "ae", "decomposed"],
)
def test_every_spelling_of_an_umlaut_is_the_same_word(spelling: str) -> None:
    assert INDEX.terms(spelling) == INDEX.terms("geräte")


def test_eszett_and_ss_are_the_same_word() -> None:
    assert INDEX.terms("Außendienst") == INDEX.terms("Aussendienst")


@pytest.mark.parametrize(
    ("one", "other"),
    [("Lizenzen", "Lizenz"), ("licences", "licence"), ("Konten", "Konto"), ("disabled", "disable")],
)
def test_common_endings_do_not_matter_or_stay_a_known_gap(one: str, other: str) -> None:
    same = INDEX.terms(one) == INDEX.terms(other)
    assert same is (one != "Konten")  # an irregular plural is not covered


def test_a_short_word_keeps_its_ending() -> None:
    assert INDEX.terms("user") == ["user"]


def test_a_compound_also_counts_as_the_known_word_it_starts_or_ends_with() -> None:
    known = set(INDEX.terms("Rückgabe"))
    assert known < set(INDEX.terms("Laptoprückgabe"))
    assert set(INDEX.terms("Buchhaltung")) < set(INDEX.terms("Lohnbuchhaltung"))
    assert set(INDEX.terms("Lizenz")) < set(INDEX.terms("Lizenzentfernung"))


def test_a_compound_without_a_known_part_stays_one_word() -> None:
    assert len(INDEX.terms("Speiseplankarte")) == 1


def test_numbers_and_group_names_are_words_too() -> None:
    assert INDEX.terms("GRP-CRM 30") == ["grp", "crm", "30"]
