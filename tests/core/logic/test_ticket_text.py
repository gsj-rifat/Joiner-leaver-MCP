# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest

from jml_mcp.core.logic.ticket_text import clean_ticket_text


def test_plain_text_and_umlauts_are_unchanged() -> None:
    text = "Neuer Mitarbeiter: Jörg Müller\nBitte Konto anlegen.\tDanke"
    assert clean_ticket_text(text, 1000) == text


def test_line_endings_are_unified() -> None:
    assert clean_ticket_text("a\r\nb\rc", 100) == "a\nb\nc"


def test_invisible_and_control_characters_are_removed() -> None:
    zero_width = "ig\u200bnore"
    bidi = "abc\u202edef"
    nul_and_bell = "x\x00y\x07z"
    assert clean_ticket_text(zero_width, 100) == "ignore"
    assert clean_ticket_text(bidi, 100) == "abcdef"
    assert clean_ticket_text(nul_and_bell, 100) == "xyz"


@pytest.mark.parametrize(
    "hidden",
    [
        "\ufe0f",  # variation selector
        "\U000e0101",  # variation selector supplement
        "\u180b",  # Mongolian free variation selector
        "\u034f",  # combining grapheme joiner
        "\u3164",  # Hangul filler
        "\uffa0",  # halfwidth Hangul filler
        "\u2800",  # braille blank
        "\U000e0041",  # tag character, a format character
        "\u0378",  # unassigned code point
    ],
)
def test_other_invisible_characters_are_removed(hidden: str) -> None:
    assert clean_ticket_text(f"a{hidden}b", 100) == "ab"


def test_unicode_line_and_paragraph_separators_become_newlines() -> None:
    assert clean_ticket_text("a\u2028b\u2029c", 100) == "a\nb\nc"


def test_text_is_normalised_to_nfc() -> None:
    decomposed = "Mu\u0308ller"
    assert clean_ticket_text(decomposed, 100) == "M\u00fcller"


def test_long_text_is_cut_and_marked_within_the_limit() -> None:
    result = clean_ticket_text("a" * 500, 100)
    assert len(result) == 100
    assert result.endswith("[truncated]")


def test_text_exactly_at_the_limit_is_not_marked() -> None:
    assert clean_ticket_text("a" * 100, 100) == "a" * 100


def test_a_limit_too_small_for_the_mark_is_a_hard_cut() -> None:
    assert clean_ticket_text("a" * 50, 5) == "aaaaa"
