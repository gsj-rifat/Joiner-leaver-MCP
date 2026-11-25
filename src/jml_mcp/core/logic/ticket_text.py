import unicodedata

_KEPT_CONTROLS = {"\n", "\t"}
_MARK = "\n[truncated]"


def clean_ticket_text(text: str, limit: int) -> str:
    """Make ticket text safe to hand on: drop control and invisible format characters, cap length.

    This does not make the text trustworthy. It stays data, whatever it says. It only removes
    characters that hide content from a reader, such as zero width spaces and bidi overrides,
    and bounds the size so a ticket cannot flood a prompt or a log.
    """
    kept = [
        char
        for char in unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
        if char in _KEPT_CONTROLS or unicodedata.category(char) not in {"Cc", "Cf", "Cs", "Co"}
    ]
    cleaned = "".join(kept)
    if len(cleaned) <= limit:
        return cleaned
    if limit <= len(_MARK):
        return cleaned[:limit]
    return cleaned[: limit - len(_MARK)] + _MARK
