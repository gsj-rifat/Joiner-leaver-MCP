# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import re
import unicodedata

from jml_mcp.core.logic.german_text import fold_german
from jml_mcp.core.logic.upn import is_valid_upn

_NAME_PART = re.compile(r"[a-z]+(-[a-z]+)*", re.ASCII)
_MAX_LENGTH = 200  # our own cap, not a limit of the directory


def name_key(name: str) -> str:
    """The form in which two spellings of one full name are equal.

    Case, extra whitespace and the German spellings (ä or ae, ß or ss) do not matter, as in the
    account name rule of the runbook. Everything else does: this never guesses a similar name.
    """
    return " ".join(fold_german(name).split())


def is_readable_name(name: str) -> bool:
    """One line that looks to an approver exactly like what the directory will store.

    No line break, no double or outer space, and no invisible or direction changing character.
    """
    single_line = " ".join(name.split())
    return 0 < len(name) <= _MAX_LENGTH and name == single_line and name.isprintable()


def account_upn(name: str, domain: str) -> str | None:
    """`Jan-Luca Schröder` -> `jan-luca.schroeder@domain`, as the onboarding runbook says.

    None when the rule does not cover the name: no last name, a title, or a letter that has no
    plain spelling. Dropping such a letter would silently give the person another name.
    """
    decomposed = unicodedata.normalize("NFD", name_key(name))
    parts = "".join(c for c in decomposed if not unicodedata.combining(c)).split(" ")
    if len(parts) < 2 or not all(_NAME_PART.fullmatch(part) for part in parts):
        return None
    upn = f"{'.'.join(parts)}@{domain}"
    return upn if is_valid_upn(upn, domain) else None
