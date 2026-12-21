# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Two spellings of one name share a key, two different names never do."""

import pytest

from jml_mcp.core.logic.person_name import name_key


@pytest.mark.parametrize(
    "spelling",
    [
        "Thomas Müller",
        "thomas müller",
        "THOMAS MÜLLER",
        "Thomas Mueller",
        "  Thomas \t Müller\n",
        "Thomas\u00a0Müller",
        "Thomas Mu\u0308ller",  # u and a separate umlaut mark, as some systems store it
    ],
)
def test_spellings_of_one_name_share_a_key(spelling: str) -> None:
    assert name_key(spelling) == "thomas mueller"


def test_sharp_s_is_written_ss_as_in_the_account_name() -> None:
    assert name_key("Jörg Weiß") == name_key("Joerg Weiss")


@pytest.mark.parametrize(
    "other",
    [
        "Thomas Müllner",
        "Thomas Muller",
        "Thomas",
        "Müller",
        "Müller Thomas",
        "Thomas Müller (Vertrieb)",
        "Thomas-Müller",
    ],
)
def test_a_similar_name_is_a_different_name(other: str) -> None:
    assert name_key(other) != name_key("Thomas Müller")


@pytest.mark.parametrize("blank", ["", " ", "\t\n"])
def test_a_blank_name_has_an_empty_key(blank: str) -> None:
    assert name_key(blank) == ""
