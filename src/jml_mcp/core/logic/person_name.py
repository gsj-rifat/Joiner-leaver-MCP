import unicodedata

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})


def name_key(name: str) -> str:
    """The form in which two spellings of one full name are equal.

    Case, extra whitespace and the German spellings (ä or ae, ß or ss) do not matter, as in the
    account name rule of the runbook. Everything else does: this never guesses a similar name.
    """
    folded = unicodedata.normalize("NFC", name).casefold().translate(_UMLAUTS)
    return " ".join(folded.split())
