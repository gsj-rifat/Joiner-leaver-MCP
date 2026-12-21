# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Makes German and English words comparable, with simple rules and no dictionary."""

import re
from collections.abc import Iterable

from jml_mcp.core.logic.german_text import fold_german

_WORD = re.compile(r"[a-z0-9]+")
_FILLER = frozenset(
    """
    der die das den dem des ein eine einen einem einer und oder ist sind war wird werden zu zum
    zur im in am an auf aus bei mit von vom fuer nicht nur nach vor bis ab ich wir sie er es uns
    ihr ihre sein seine auch so dass wie als wenn man hat haben bitte danke hallo gruss kann noch
    schon mehr keine kein alle alles
    the a an and or is are was be been to of in on at for with from by as it its this that he she
    his her they we you i us our my me not no only also can will has have do does please thanks hi
    if so all any who what which when just there
    """.split()
)
_ENDINGS = ("ungen", "ung", "ern", "en", "er", "es", "em", "ing", "ed", "e", "n", "s")
_MIN_STEM = 4
_MIN_COMPOUND = 8
_MIN_PART = 5  # a known word that a compound starts or ends with
_MIN_REST = 3


def plain_words(text: str) -> list[str]:
    """The words that carry meaning, in one spelling."""
    words = _WORD.findall(fold_german(text))
    return [word for word in words if len(word) > 1 and word not in _FILLER]


def _stem(word: str) -> str:
    for ending in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= _MIN_STEM:
            return word.removesuffix(ending)
    return word


class WordIndex:
    """Turns text into comparable terms. It knows the words of the runbooks, to split compounds."""

    def __init__(self, texts: Iterable[str]) -> None:
        words = {word for text in texts for word in plain_words(text)}
        self._known = {word for word in words if len(word) >= _MIN_PART and word.isalpha()}

    def terms(self, text: str) -> list[str]:
        terms = []
        for word in plain_words(text):
            terms.append(_stem(word))
            terms += sorted({_stem(part) for part in self._parts(word)})
        return terms

    def _parts(self, word: str) -> set[str]:
        """`laptoprueckgabe` also counts as `laptop`, and as `rueckgabe` if a runbook has it."""
        if len(word) < _MIN_COMPOUND:
            return set()
        heads = {word[:end] for end in range(_MIN_PART, len(word) - _MIN_REST + 1)}
        tails = {word[start:] for start in range(_MIN_REST, len(word) - _MIN_PART + 1)}
        return (heads | tails) & self._known
