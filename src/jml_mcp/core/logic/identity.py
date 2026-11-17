def normalize_id(value: str) -> str:
    """Canonical form for comparing identifiers: ignores case and surrounding whitespace."""
    return value.strip().casefold()
