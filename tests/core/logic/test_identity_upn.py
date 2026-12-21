# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest

from jml_mcp.core.logic.identity import normalize_id
from jml_mcp.core.logic.upn import is_valid_upn

from ...factories import DOMAIN


def test_normalize_id_ignores_case_and_whitespace() -> None:
    assert normalize_id("  ACC-1\t") == "acc-1"


@pytest.mark.parametrize(
    "value",
    ["max.muster@test.example.com", "Max.Muster@Test.Example.COM", "a1_b-c@test.example.com"],
)
def test_valid_upn(value: str) -> None:
    assert is_valid_upn(value, DOMAIN)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "max.muster",
        "@test.example.com",
        "a@evil.com",
        "a@test.example.com.evil.com",
        "a@sub.test.example.com",
        "a@evil.com@test.example.com",
        "a@test.example.com@evil.com",
        "a b@test.example.com",
        " a@test.example.com",
        "a@test.example.com ",
        "a@test.example.com\n",
        "-a@test.example.com",
        "a;rm -rf@test.example.com",
        "a/../b@test.example.com",
        "max@test.exampl" + chr(0x435) + ".com",
        "m" + chr(0x430) + "x@test.example.com",
        ("a" * 65) + "@test.example.com",
    ],
)
def test_invalid_upn(value: str) -> None:
    assert not is_valid_upn(value, DOMAIN)
