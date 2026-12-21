# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The runbook's account name rule. A name it does not cover gives None, never a guess."""

import pytest

from jml_mcp.core.logic.person_name import account_upn

DOMAIN = "test.example.com"


@pytest.mark.parametrize(
    ("name", "local"),
    [
        ("Lena Wagner", "lena.wagner"),
        ("  Lena \t WAGNER ", "lena.wagner"),
        ("Jan-Luca Schröder", "jan-luca.schroeder"),
        ("Amelie Roth-Brandt", "amelie.roth-brandt"),
        ("Fabian Groß", "fabian.gross"),
        ("Max Mo\u0308ller", "max.moeller"),
        ("André Dubois", "andre.dubois"),
        ("Anna Maria Schmidt", "anna.maria.schmidt"),
    ],
)
def test_a_full_name_becomes_an_account_name(name: str, local: str) -> None:
    assert account_upn(name, DOMAIN) == f"{local}@{DOMAIN}"


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        "Lena",
        "Dr. Lena Wagner",
        "Wagner, Lena",
        "Lena Wagner2",
        "Paweł Nowak",  # the stroke is part of the letter, so dropping it would change the name
        "Лена Вагнер",
        "Lena O'Neil",
        "Lena\u200b Wagner",
        "Lena -Wagner",
        "lena.wagner@evil.example",
        "Lena " + "x" * 70,
    ],
)
def test_a_name_the_rule_does_not_cover_gives_no_account_name(name: str) -> None:
    assert account_upn(name, DOMAIN) is None
