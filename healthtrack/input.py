"""Bounded symptom input parsing, Unicode normalization, and alias mapping."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from healthtrack import config
from healthtrack.errors import InputError
from healthtrack.safety import has_emergency_token, normalize_token
from healthtrack.vocab import Vocabulary

_TEXT_SPLIT_RE = re.compile(r"[,;\r\n]+")


@dataclass(frozen=True)
class ParsedSymptoms:
    """Validated, deduplicated canonical symptom selection."""

    symptom_ids: tuple[str, ...]
    recognized_labels: tuple[str, ...]
    unrecognized_count: int
    is_urgent: bool = False


def parse_symptoms(
    selected_values: Sequence[str],
    raw_text: str,
    vocab: Vocabulary,
) -> ParsedSymptoms:
    """Validate bounds, normalize tokens, detect urgency, and map to canonical IDs.

    Args:
        selected_values: Checkbox values submitted from the form.
        raw_text: Optional delimiter-separated symptom text.
        vocab: Canonical vocabulary loaded from profiles.json.

    Returns:
        ParsedSymptoms with canonical IDs in vocabulary order.

    Raises:
        InputError: With code 'TOO_LONG', 'EMPTY_INPUT', or 'UNMAPPED'.
    """
    if len(raw_text) > config.MAX_TEXT_CHARS:
        raise InputError(
            "TOO_LONG",
            selected_ids=[v for v in selected_values if v in vocab.id_to_display],
            symptoms_text=raw_text[: config.MAX_TEXT_CHARS],
        )

    raw_tokens = [tok for tok in _TEXT_SPLIT_RE.split(raw_text) if tok.strip()]
    normalized_tokens = [normalize_token(tok) for tok in raw_tokens]
    normalized_tokens = [tok for tok in normalized_tokens if tok]

    clean_selected = [v.strip() for v in selected_values if v and v.strip()]
    total_tokens = len(clean_selected) + len(normalized_tokens)

    if total_tokens > config.MAX_TOKENS or any(
        len(tok) > config.MAX_TOKEN_CHARS for tok in normalized_tokens
    ):
        raise InputError(
            "TOO_LONG",
            selected_ids=[v for v in clean_selected if v in vocab.id_to_display],
            symptoms_text=raw_text,
        )

    if total_tokens == 0:
        raise InputError("EMPTY_INPUT", symptoms_text=raw_text)

    # Emergency check runs before unknown-term rejection or model scoring.
    if has_emergency_token(normalized_tokens):
        return ParsedSymptoms(
            symptom_ids=(),
            recognized_labels=(),
            unrecognized_count=0,
            is_urgent=True,
        )

    recognized_ids: set[str] = set()
    unrecognized_count = 0

    for val in clean_selected:
        if val in vocab.id_to_display:
            recognized_ids.add(val)
        else:
            unrecognized_count += 1

    for tok in normalized_tokens:
        if tok in vocab.label_to_id:
            recognized_ids.add(vocab.label_to_id[tok])
        elif tok in vocab.aliases:
            recognized_ids.add(vocab.aliases[tok])
        else:
            unrecognized_count += 1

    if not recognized_ids:
        raise InputError(
            "UNMAPPED",
            selected_ids=[],
            symptoms_text=raw_text,
        )

    ordered_ids = tuple(fid for fid in vocab.features if fid in recognized_ids)
    ordered_labels = tuple(vocab.id_to_display[fid] for fid in ordered_ids)

    return ParsedSymptoms(
        symptom_ids=ordered_ids,
        recognized_labels=ordered_labels,
        unrecognized_count=unrecognized_count,
        is_urgent=False,
    )
