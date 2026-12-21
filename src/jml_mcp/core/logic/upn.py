# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import re

_LOCAL_PART = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}", re.ASCII | re.IGNORECASE)


def is_valid_upn(value: str, domain: str) -> bool:
    """True only for `local@domain` where domain is exactly the configured test domain.

    Strict on purpose: no whitespace stripping and ASCII only, so the validated string is
    the string that is used later, and lookalike domains cannot pass.
    """
    local, separator, host = value.partition("@")
    if not separator or "@" in host or not host.isascii():
        return False
    return _LOCAL_PART.fullmatch(local) is not None and host.casefold() == domain.casefold()
