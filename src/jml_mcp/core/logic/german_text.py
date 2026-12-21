# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import unicodedata

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})


def fold_german(text: str) -> str:
    """Lower case, with ä, ö, ü and ß written as ae, oe, ue and ss, however they were typed."""
    return unicodedata.normalize("NFC", text).casefold().translate(_UMLAUTS)
