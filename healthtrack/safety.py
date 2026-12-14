"""Emergency-token detection on normalized whole symptom tokens.

Safety overrides run before unknown-term rejection and before model scoring.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

EMERGENCY_TOKENS: frozenset[str] = frozenset(
    {
        "chest pain",
        "severe chest pain",
        "difficulty breathing",
        "severe difficulty breathing",
    }
)

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_token(raw: str) -> str:
    """Apply Unicode NFKC normalization, casefolding, and whitespace collapsing."""
    nfkc = unicodedata.normalize("NFKC", raw)
    collapsed = _WHITESPACE_RE.sub(" ", nfkc.casefold()).strip()
    return collapsed


def has_emergency_token(normalized_tokens: Iterable[str]) -> bool:
    """Return True if any normalized whole token matches an emergency phrase."""
    return any(tok in EMERGENCY_TOKENS for tok in normalized_tokens)
