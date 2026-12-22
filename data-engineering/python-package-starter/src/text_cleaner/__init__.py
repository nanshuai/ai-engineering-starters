"""Public API for a small text-cleaning library."""

import unicodedata

__all__ = ["normalize"]


def normalize(text: str, *, casefold: bool = False) -> str:
    """Normalize compatibility characters and collapse whitespace."""
    value = " ".join(unicodedata.normalize("NFKC", text).split())
    return value.casefold() if casefold else value
