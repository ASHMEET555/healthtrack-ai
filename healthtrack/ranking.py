"""Deterministic probability ranking shared by evaluation and web display.

Both offline training evaluation (scripts/train.py) and live inference
(healthtrack/model.py) call ``rank_scores`` so top-k accuracy and displayed
predictions always follow the exact same tie-breaking contract:
    1. Descending probability score
    2. Ascending condition label (alphabetical)
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from healthtrack.errors import PredictionUnavailable

PROBABILITY_SUM_TOL = 1e-8


def rank_scores(
    classes: Sequence[str],
    probabilities: Sequence[float],
    top_k: int = 3,
) -> list[dict[str, float | str]]:
    """Validate a full probability distribution and return the top-k ranked rows.

    Original full-distribution probabilities are preserved without
    re-normalizing across the top-k slice.

    Args:
        classes: Ordered sequence of unique condition labels.
        probabilities: Full probability distribution aligned with ``classes``.
        top_k: Number of top-ranked conditions to return (default 3).

    Returns:
        List of ``top_k`` dicts with ``condition`` (str) and ``confidence`` (float).

    Raises:
        PredictionUnavailable: If lengths mismatch, class count is below ``top_k``,
            labels duplicate, or probabilities are non-finite / out of bounds /
            do not sum to 1.0 within ``1e-8``.
    """
    if len(classes) != len(probabilities):
        raise PredictionUnavailable("Class labels and probability vector length mismatch")
    if len(classes) < top_k or top_k < 1:
        raise PredictionUnavailable("Insufficient classes for top-k ranking")
    if len(set(classes)) != len(classes):
        raise PredictionUnavailable("Duplicate condition labels in prediction output")

    clean_probs: list[float] = []
    for raw_p in probabilities:
        if isinstance(raw_p, bool):
            raise PredictionUnavailable("Boolean value is not a valid probability")
        p = float(raw_p)
        if not math.isfinite(p) or p < 0.0 or p > 1.0:
            raise PredictionUnavailable("Probability value is non-finite or out of [0, 1]")
        clean_probs.append(p)

    prob_sum = sum(clean_probs)
    if not math.isfinite(prob_sum) or abs(prob_sum - 1.0) > PROBABILITY_SUM_TOL:
        raise PredictionUnavailable("Probability distribution does not sum to 1.0")

    # Sort descending by probability, then ascending alphabetically by label.
    paired = sorted(
        zip(classes, clean_probs),
        key=lambda item: (-item[1], item[0]),
    )
    return [
        {"condition": label, "confidence": prob}
        for label, prob in paired[:top_k]
    ]
