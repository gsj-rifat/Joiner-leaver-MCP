# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import unicodedata

_KEPT_CONTROLS = {"\n", "\t"}
_LINE_BREAKS = {"\u2028", "\u2029"}  # category Zl and Zp: treated as a plain newline
_DROPPED_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn"}
# Invisible or blank looking characters that are not in a dropped category.
_DROPPED_CHARS = {
    "\u034f",  # combining grapheme joiner
    "\u115f",
    "\u1160",  # Hangul fillers
    "\u3164",
    "\uffa0",
    "\u2800",  # braille blank
}
_DROPPED_RANGES = (
    (0x180B, 0x180F),  # Mongolian free variation selectors
    (0xFE00, 0xFE0F),  # variation selectors
    (0xE0100, 0xE01EF),  # variation selectors supplement
)
_MARK = "\n[truncated]"


def _is_kept(char: str) -> bool:
    if char in _KEPT_CONTROLS:
        return True
    if char in _DROPPED_CHARS or unicodedata.category(char) in _DROPPED_CATEGORIES:
        return False
    return not any(low <= ord(char) <= high for low, high in _DROPPED_RANGES)


def clean_ticket_text(text: str, limit: int) -> str:
    """Make ticket text safe to hand on: drop control and invisible format characters, cap length.

    This does not make the text trustworthy. It stays data, whatever it says. It only removes
    characters that hide content from a reader, such as zero width spaces, bidi overrides and
    variation selectors,
    and bounds the size so a ticket cannot flood a prompt or a log.
    """
    unified = text.replace("\r\n", "\n").replace("\r", "\n")
    for char in _LINE_BREAKS:
        unified = unified.replace(char, "\n")
    cleaned = "".join(c for c in unicodedata.normalize("NFC", unified) if _is_kept(c))
    if len(cleaned) <= limit:
        return cleaned
    if limit <= len(_MARK):
        return cleaned[:limit]
    return cleaned[: limit - len(_MARK)] + _MARK


def one_line(text: str, limit: int) -> str:
    """Cleaned text on a single line, so it cannot pretend to be a line of its own."""
    return " ".join(clean_ticket_text(text, limit).split())
