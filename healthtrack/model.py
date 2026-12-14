"""Linear multiclass symptom predictor using validated JSON weights.

Vectorizes canonical symptom IDs into the exact binary feature order used
during training, computes numerically stable softmax probabilities, validates
the output distribution, and returns the top-3 ranked conditions via the
shared ``rank_scores`` helper.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import numpy as np

from healthtrack.artifact import ModelArtifact, load_artifact
from healthtrack.errors import PredictionUnavailable
from healthtrack.ranking import PROBABILITY_SUM_TOL, rank_scores
from healthtrack.vocab import Vocabulary, load_vocabulary


class Predictor:
    """Read-only in-memory multiclass symptom classifier."""

    def __init__(self, artifact: ModelArtifact) -> None:
        self.artifact = artifact
        self._feature_index: dict[str, int] = {
            fid: idx for idx, fid in enumerate(artifact.features)
        }

    @property
    def features(self) -> tuple[str, ...]:
        """Ordered canonical symptom IDs expected by the model."""
        return self.artifact.features

    @property
    def classes(self) -> tuple[str, ...]:
        """Ordered condition labels corresponding to model rows."""
        return self.artifact.classes

    def vectorize(self, symptom_ids: Iterable[str]) -> np.ndarray:
        """Build a 1D binary float64 feature vector in training column order.

        Unreported symptoms remain 0.0; recognized symptoms are set to 1.0.
        Raises PredictionUnavailable if no symptoms are given or any ID is unknown.
        """
        vec = np.zeros(len(self.artifact.features), dtype=np.float64)
        count = 0
        for sid in symptom_ids:
            idx = self._feature_index.get(sid)
            if idx is None:
                raise PredictionUnavailable(f"Unrecognized symptom ID in predictor: {sid!r}")
            vec[idx] = 1.0
            count += 1
        if count == 0:
            raise PredictionUnavailable("Cannot score an empty symptom vector")
        return vec

    def predict_proba_matrix(self, X: np.ndarray) -> np.ndarray:
        """Compute full multiclass softmax probabilities for a 2D feature matrix.

        Uses log-sum-exp / max-shift stabilization to prevent overflow:
            shifted = logits - max(logits, axis=1, keepdims=True)
            probs = exp(shifted) / sum(exp(shifted), axis=1, keepdims=True)
        """
        arr = np.asarray(X, dtype=np.float64)
        n_features = len(self.artifact.features)
        n_classes = len(self.artifact.classes)

        if arr.ndim != 2 or arr.shape[0] < 1 or arr.shape[1] != n_features:
            raise PredictionUnavailable("Malformed feature matrix shape for inference")
        if not np.all(np.isfinite(arr)):
            raise PredictionUnavailable("Feature matrix contains non-finite values")

        logits = arr @ self.artifact.coefficients.T + self.artifact.intercepts
        if not np.all(np.isfinite(logits)):
            raise PredictionUnavailable("Computed logits contain non-finite values")

        shifted = logits - np.max(logits, axis=1, keepdims=True)
        exp_logits = np.exp(shifted)
        row_sums = np.sum(exp_logits, axis=1, keepdims=True)
        if not np.all(np.isfinite(row_sums)) or np.any(row_sums <= 0.0):
            raise PredictionUnavailable("Invalid softmax denominator")

        probs = exp_logits / row_sums
        if probs.shape != (arr.shape[0], n_classes):
            raise PredictionUnavailable("Unexpected probability matrix shape")
        if not np.all(np.isfinite(probs)) or np.any(probs < 0.0) or np.any(probs > 1.0):
            raise PredictionUnavailable("Computed probabilities are out of bounds")
        if np.any(np.abs(np.sum(probs, axis=1) - 1.0) > PROBABILITY_SUM_TOL):
            raise PredictionUnavailable("Computed probability rows do not sum to 1.0")

        return probs

    def predict_proba_row(self, symptom_ids: Iterable[str]) -> np.ndarray:
        """Compute the 1D full probability vector for a single symptom set."""
        row = self.vectorize(symptom_ids).reshape(1, -1)
        return self.predict_proba_matrix(row)[0]

    def predict_top3(self, symptom_ids: Iterable[str]) -> list[dict[str, float | str]]:
        """Score recognized symptoms and return the top three ranked conditions."""
        probs = self.predict_proba_row(symptom_ids)
        return rank_scores(self.artifact.classes, probs.tolist(), top_k=3)


def load_predictor(
    artifact_path: Path | str,
    vocab: Vocabulary | None = None,
) -> Predictor:
    """Load and validate a Predictor against the canonical profiles.json vocabulary."""
    active_vocab = vocab if vocab is not None else load_vocabulary()
    artifact = load_artifact(
        artifact_path,
        expected_features=active_vocab.features,
        expected_conditions=active_vocab.conditions,
    )
    return Predictor(artifact)
