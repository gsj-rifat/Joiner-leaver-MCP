# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0


def normalize_id(value: str) -> str:
    """Canonical form for comparing identifiers: ignores case and surrounding whitespace."""
    return value.strip().casefold()
