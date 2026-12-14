"""Safe JSON model artifact loader and boundary schema validator.

No executable serialization formats (pickle, joblib) are used at runtime.
Instead, ``load_artifact`` reads a small numeric UTF-8 JSON file and verifies:
  - schema_version == 1
  - supported model_kind and non-empty dataset_sha256
  - exact ordered feature vocabulary match against profiles.json
  - exact expected condition label set with no duplicates
  - exact matrix dimensions and finite float parameters (no NaN/Inf)
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from healthtrack.errors import PredictionUnavailable

SUPPORTED_SCHEMA_VERSION = 1
SUPPORTED_MODEL_KINDS = frozenset({"logistic_regression", "bernoulli_nb"})


@dataclass(frozen=True)
class ModelArtifact:
    """Validated numeric parameters for linear multiclass scoring."""

    schema_version: int
    model_kind: str
    dataset_sha256: str
    features: tuple[str, ...]
    classes: tuple[str, ...]
    coefficients: np.ndarray  # shape: (n_classes, n_features), dtype float64
    intercepts: np.ndarray    # shape: (n_classes,), dtype float64


def _is_real_number(val: object) -> bool:
    """Return True if val is an int or float (explicitly excluding bool)."""
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def load_artifact(
    path: Path | str,
    expected_features: Sequence[str] | None = None,
    expected_conditions: Sequence[str] | None = None,
) -> ModelArtifact:
    """Load and strictly validate a numeric JSON model artifact.

    Args:
        path: Local filesystem path to ``model.json``.
        expected_features: Canonical ordered symptom feature IDs from profiles.json.
            When provided, the artifact's feature list must match in both membership
            and exact order to prevent silent column misalignment.
        expected_conditions: Expected condition labels. When provided, the
            artifact's class set must match exactly.

    Returns:
        A validated immutable ``ModelArtifact``.

    Raises:
        PredictionUnavailable: If the file is missing, unreadable, malformed,
            incompatible, or contains invalid/non-finite numeric parameters.
    """
    artifact_path = Path(path)
    try:
        raw_text = artifact_path.read_text(encoding="utf-8")
        payload = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PredictionUnavailable("Model artifact could not be loaded") from exc

    if not isinstance(payload, dict):
        raise PredictionUnavailable("Model artifact root must be a JSON object")

    schema_version = payload.get("schema_version")
    if isinstance(schema_version, bool) or schema_version != SUPPORTED_SCHEMA_VERSION:
        raise PredictionUnavailable("Unsupported model artifact schema version")

    model_kind = payload.get("model_kind")
    if not isinstance(model_kind, str) or model_kind not in SUPPORTED_MODEL_KINDS:
        raise PredictionUnavailable("Unsupported or missing model_kind")

    dataset_sha256 = payload.get("dataset_sha256")
    if not isinstance(dataset_sha256, str) or not dataset_sha256.strip():
        raise PredictionUnavailable("Missing dataset_sha256 in model artifact")

    features = payload.get("features")
    if (
        not isinstance(features, list)
        or not features
        or not all(isinstance(f, str) and f for f in features)
        or len(set(features)) != len(features)
    ):
        raise PredictionUnavailable("Invalid or duplicate feature list in model artifact")

    if expected_features is not None and list(features) != list(expected_features):
        raise PredictionUnavailable("Artifact feature order does not match canonical vocabulary")

    classes = payload.get("classes")
    if (
        not isinstance(classes, list)
        or len(classes) < 3
        or not all(isinstance(c, str) and c for c in classes)
        or len(set(classes)) != len(classes)
    ):
        raise PredictionUnavailable("Invalid or duplicate class labels in model artifact")

    if expected_conditions is not None and set(classes) != set(expected_conditions):
        raise PredictionUnavailable("Artifact classes do not match expected conditions")

    raw_coef = payload.get("coefficients")
    raw_intercept = payload.get("intercepts")
    if not isinstance(raw_coef, list) or not isinstance(raw_intercept, list):
        raise PredictionUnavailable("Model coefficients and intercepts must be lists")

    n_classes = len(classes)
    n_features = len(features)
    if len(raw_coef) != n_classes or len(raw_intercept) != n_classes:
        raise PredictionUnavailable("Model parameter row count does not match class count")

    for row in raw_coef:
        if (
            not isinstance(row, list)
            or len(row) != n_features
            or not all(_is_real_number(v) for v in row)
        ):
            raise PredictionUnavailable("Model coefficient matrix shape or numeric type invalid")

    if not all(_is_real_number(v) for v in raw_intercept):
        raise PredictionUnavailable("Model intercept values must be numeric")

    coefficients = np.asarray(raw_coef, dtype=np.float64)
    intercepts = np.asarray(raw_intercept, dtype=np.float64)

    if coefficients.shape != (n_classes, n_features) or intercepts.shape != (n_classes,):
        raise PredictionUnavailable("Model parameter array shapes invalid")
    if not (np.all(np.isfinite(coefficients)) and np.all(np.isfinite(intercepts))):
        raise PredictionUnavailable("Model parameters contain non-finite values")

    return ModelArtifact(
        schema_version=schema_version,
        model_kind=model_kind,
        dataset_sha256=dataset_sha256,
        features=tuple(features),
        classes=tuple(classes),
        coefficients=coefficients,
        intercepts=intercepts,
    )
