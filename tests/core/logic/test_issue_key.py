# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest

from jml_mcp.core.logic.issue_key import is_valid_issue_key


@pytest.mark.parametrize("key", ["HR-1", "HR-142", "JML-90210", "A1-7", "ABCDEFGHIJ-999999999"])
def test_normal_keys_are_accepted(key: str) -> None:
    assert is_valid_issue_key(key)


@pytest.mark.parametrize(
    "key",
    [
        "",
        "hr-1",  # lower case
        "HR-0",  # numbers start at 1
        "HR-01",
        "HR-",
        "-1",
        "H-1",  # project keys have at least two characters
        "HR-1234567890",  # too many digits
        "HR-1 ",  # no stripping
        " HR-1",
        "HR-1\n",
        "HR/1",
        "HR-1/../x",
        "HR-1?x=1",
        "http://evil.example/HR-1",
        "\uff28\uff32-1",  # full width letters
        "HR-\u0661",  # Arabic-Indic digit
    ],
)
def test_anything_else_is_rejected(key: str) -> None:
    assert not is_valid_issue_key(key)
