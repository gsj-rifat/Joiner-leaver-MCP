# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import re

_ISSUE_KEY = re.compile(r"[A-Z][A-Z0-9]{1,9}-[1-9][0-9]{0,8}", re.ASCII)


def is_valid_issue_key(value: str) -> bool:
    """True only for a Jira style key such as `HR-142`.

    Strict on purpose: the key ends up in a URL path later, so no whitespace, no slashes, no
    lower case and nothing that is not ASCII is accepted. The check never strips its input.
    """
    return _ISSUE_KEY.fullmatch(value) is not None
