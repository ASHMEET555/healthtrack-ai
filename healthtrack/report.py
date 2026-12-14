"""Shared prediction report builder for HTML rendering and JSON download."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

from healthtrack import config


def build_report(
    recognized_labels: Sequence[str],
    predictions: Sequence[dict[str, float | str]],
    model_kind: str,
    dataset_sha256: str,
    unrecognized_count: int = 0,
) -> dict:
    """Build one canonical report object rendered in HTML and saved as JSON.

    Excludes raw user input and unrecognized terms to minimize stored text.
    """
    formatted_predictions = [
        {
            "condition": str(item["condition"]),
            "confidence": float(item["confidence"]),
            "confidence_percent": round(float(item["confidence"]) * 100.0, 1),
        }
        for item in predictions
    ]

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_kind": model_kind,
        "dataset_sha256": dataset_sha256,
        "recognized_symptoms": list(recognized_labels),
        "unrecognized_count": int(unrecognized_count),
        "predictions": formatted_predictions,
        "disclaimer": config.DISCLAIMER_TEXT,
        "score_explanation": config.SCORE_EXPLANATION_TEXT,
        "urgency_notice": config.URGENCY_TEXT,
    }
