"""Train, evaluate, verify, and export the HealthTrack symptom classifier.

Usage:
    python -m scripts.train

Workflow:
    1. Read and validate data/cases.csv (schema, vocabulary, split invariants).
    2. Fit LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000) on train only.
    3. Evaluate validation and test splits against a train-frequency baseline using
       shared rank_scores tie-breaking, macro F1, confusion matrix, and 5-bin ECE.
    4. Export numeric weights to artifacts/model.json and verify full probability
       matrix parity (atol=1e-8) between sklearn and the JSON-backed Predictor.
    5. Write measured evaluation results to artifacts/metrics.json.
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score

from healthtrack import config
from healthtrack.artifact import SUPPORTED_SCHEMA_VERSION
from healthtrack.model import load_predictor
from healthtrack.ranking import rank_scores
from healthtrack.vocab import DEFAULT_PROFILES_PATH, Vocabulary, load_vocabulary
from scripts.generate import CSV_FIELDS, DEFAULT_OUTPUT_PATH as DEFAULT_CASES_PATH, true_posterior

DEFAULT_MODEL_PATH = config.DEFAULT_ARTIFACT_PATH
DEFAULT_METRICS_PATH = config.ARTIFACTS_DIR / "metrics.json"
PARITY_ATOL = 1e-8


def sha256_file(path: Path) -> str:
    """Return the hex SHA-256 digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_and_validate_cases(
    cases_path: Path,
    vocab: Vocabulary,
) -> dict[str, list[dict[str, str]]]:
    """Read cases.csv and verify schema, vocabulary, label support, and group isolation."""
    feature_set = set(vocab.features)
    expected_conditions = set(vocab.conditions)

    with cases_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != CSV_FIELDS:
            raise ValueError(f"Unexpected CSV header: {reader.fieldnames}")
        rows = list(reader)

    if not rows:
        raise ValueError("Dataset CSV is empty")

    splits: dict[str, list[dict[str, str]]] = {"train": [], "validation": [], "test": []}
    split_groups: dict[str, set[str]] = {"train": set(), "validation": set(), "test": set()}
    seen_case_ids: set[str] = set()

    for row in rows:
        cid = row["case_id"]
        if cid in seen_case_ids:
            raise ValueError(f"Duplicate case_id: {cid}")
        seen_case_ids.add(cid)

        sp = row["split"]
        if sp not in splits:
            raise ValueError(f"Unknown split {sp!r} in case {cid}")

        cond = row["condition"]
        if cond not in expected_conditions:
            raise ValueError(f"Unknown condition {cond!r} in case {cid}")

        sids = [s for s in row["symptom_ids"].split("|") if s]
        if not sids or not set(sids).issubset(feature_set):
            raise ValueError(f"Invalid symptom_ids in case {cid}: {row['symptom_ids']!r}")

        splits[sp].append(row)
        split_groups[sp].add(row["group_id"])

    # Verify every split contains all expected conditions
    for sp, sp_rows in splits.items():
        present = {r["condition"] for r in sp_rows}
        missing = expected_conditions - present
        if missing:
            raise ValueError(f"Split {sp!r} missing condition support: {sorted(missing)}")

    # Verify no symptom-set group crosses split boundaries
    for left, right in (("train", "validation"), ("train", "test"), ("validation", "test")):
        overlap = split_groups[left] & split_groups[right]
        if overlap:
            raise ValueError(f"Group leakage between {left} and {right}: {len(overlap)} groups")

    return splits


def build_feature_matrix(rows: list[dict[str, str]], features: tuple[str, ...]) -> np.ndarray:
    """Convert case rows into a 2D binary float64 matrix in canonical feature order.

    Only symptom_ids are read; case_id, condition, group_id, and split never enter X.
    """
    feat_index = {fid: idx for idx, fid in enumerate(features)}
    X = np.zeros((len(rows), len(features)), dtype=np.float64)
    for row_idx, row in enumerate(rows):
        for sid in row["symptom_ids"].split("|"):
            X[row_idx, feat_index[sid]] = 1.0
    return X


def compute_ece_5bin(
    y_true: list[str],
    y_pred: list[str],
    max_probs: list[float],
) -> tuple[float, list[dict[str, float | int | str]]]:
    """Compute top-label Expected Calibration Error across 5 equal-width bins.

    Bins: [0.0, 0.2), [0.2, 0.4), [0.4, 0.6), [0.6, 0.8), [0.8, 1.0] (1.0 inclusive).
    """
    n = len(y_true)
    edges = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    bins_data: list[list[tuple[float, int]]] = [[] for _ in range(5)]

    for truth, pred, conf in zip(y_true, y_pred, max_probs):
        correct = 1 if truth == pred else 0
        # Place 1.0 into the last bin (index 4).
        bin_idx = min(int(conf * 5.0), 4)
        bins_data[bin_idx].append((conf, correct))

    ece = 0.0
    bin_summaries: list[dict[str, float | int | str]] = []
    for i in range(5):
        lo, hi = edges[i], edges[i + 1]
        label = f"[{lo:.1f}, {hi:.1f}{']' if i == 4 else ')'}"
        items = bins_data[i]
        count = len(items)
        if count > 0:
            mean_conf = sum(c for c, _ in items) / count
            acc = sum(ok for _, ok in items) / count
            ece += (count / n) * abs(mean_conf - acc)
            bin_summaries.append(
                {
                    "bin": label,
                    "count": count,
                    "mean_confidence": round(mean_conf, 6),
                    "accuracy": round(acc, 6),
                }
            )
        else:
            bin_summaries.append(
                {
                    "bin": label,
                    "count": 0,
                    "mean_confidence": None,
                    "accuracy": None,
                }
            )

    return round(ece, 6), bin_summaries


def compute_bayes_ceiling(
    rows: list[dict[str, str]],
    profiles_path: Path | str = DEFAULT_PROFILES_PATH,
) -> float:
    """Compute Bayes-optimal top-1 accuracy on rows using true_posterior."""
    hits = 0
    for row in rows:
        posterior = true_posterior(row["symptom_ids"].split("|"), profiles_path=profiles_path)
        best_cond = max(posterior.items(), key=lambda item: (item[1], item[0]))[0]
        if best_cond == row["condition"]:
            hits += 1
    return round(hits / len(rows), 6)


def evaluate_predictions(
    rows: list[dict[str, str]],
    classes: list[str],
    prob_matrix: np.ndarray,
) -> dict:
    """Evaluate a probability matrix using the shared rank_scores tie policy."""
    y_true = [r["condition"] for r in rows]
    y_pred_top1: list[str] = []
    max_probs: list[float] = []
    top3_hits = 0
    first_error: dict | None = None

    for row, probs in zip(rows, prob_matrix):
        ranked = rank_scores(classes, probs.tolist(), top_k=3)
        top1_label = str(ranked[0]["condition"])
        top1_conf = float(ranked[0]["confidence"])
        top3_labels = [str(item["condition"]) for item in ranked]

        y_pred_top1.append(top1_label)
        max_probs.append(top1_conf)

        if row["condition"] in top3_labels:
            top3_hits += 1

        if first_error is None and top1_label != row["condition"]:
            first_error = {
                "case_id": row["case_id"],
                "symptom_ids": row["symptom_ids"].split("|"),
                "true_condition": row["condition"],
                "predicted_top3": ranked,
            }

    n = len(y_true)
    top1_acc = sum(t == p for t, p in zip(y_true, y_pred_top1)) / n
    top3_acc = top3_hits / n
    macro_f1 = float(f1_score(y_true, y_pred_top1, labels=classes, average="macro", zero_division=0))
    cm = confusion_matrix(y_true, y_pred_top1, labels=classes).tolist()
    support = {label: int(sum(1 for t in y_true if t == label)) for label in classes}
    ece, reliability_bins = compute_ece_5bin(y_true, y_pred_top1, max_probs)

    return {
        "size": n,
        "unique_symptom_sets": len({r["group_id"] for r in rows}),
        "top1_accuracy": round(top1_acc, 6),
        "top3_accuracy": round(top3_acc, 6),
        "macro_f1": round(macro_f1, 6),
        "ece_5bin": ece,
        "reliability_bins": reliability_bins,
        "per_class_support": support,
        "confusion_matrix": {"labels": classes, "matrix": cm},
        "sample_error": first_error,
    }


def train_and_export(
    cases_path: Path | str = DEFAULT_CASES_PATH,
    profiles_path: Path | str = DEFAULT_PROFILES_PATH,
    model_output_path: Path | str = DEFAULT_MODEL_PATH,
    metrics_output_path: Path | str = DEFAULT_METRICS_PATH,
) -> dict:
    """Fit LogisticRegression on train, evaluate val/test, verify export parity, and write JSON."""
    cases_file = Path(cases_path)
    vocab = load_vocabulary(profiles_path)
    dataset_hash = sha256_file(cases_file)
    splits = load_and_validate_cases(cases_file, vocab)

    X_train = build_feature_matrix(splits["train"], vocab.features)
    y_train = [r["condition"] for r in splits["train"]]
    X_val = build_feature_matrix(splits["validation"], vocab.features)
    X_test = build_feature_matrix(splits["test"], vocab.features)

    # Fit regularized multiclass logistic regression (scikit-learn 1.10 uses alpha = 1/C).
    # Treat convergence, deprecation, and future warnings as hard training failures.
    clf = LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        warnings.simplefilter("error", DeprecationWarning)
        warnings.simplefilter("error", FutureWarning)
        clf.fit(X_train, y_train)

    classes = [str(c) for c in clf.classes_.tolist()]
    artifact_payload = {
        "schema_version": SUPPORTED_SCHEMA_VERSION,
        "model_kind": "logistic_regression",
        "dataset_sha256": dataset_hash,
        "features": list(vocab.features),
        "classes": classes,
        "coefficients": clf.coef_.tolist(),
        "intercepts": clf.intercept_.tolist(),
    }

    model_out = Path(model_output_path)
    model_out.parent.mkdir(parents=True, exist_ok=True)
    model_out.write_text(
        json.dumps(artifact_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Reload through the production boundary and verify exact probability parity on held-out splits.
    predictor = load_predictor(model_out, vocab=vocab)
    sklearn_val_probs = clf.predict_proba(X_val)
    sklearn_test_probs = clf.predict_proba(X_test)
    exported_val_probs = predictor.predict_proba_matrix(X_val)
    exported_test_probs = predictor.predict_proba_matrix(X_test)

    max_val_diff = float(np.max(np.abs(sklearn_val_probs - exported_val_probs)))
    max_test_diff = float(np.max(np.abs(sklearn_test_probs - exported_test_probs)))
    if max_val_diff > PARITY_ATOL or max_test_diff > PARITY_ATOL:
        raise RuntimeError(
            f"Export parity check failed: max_val_diff={max_val_diff}, max_test_diff={max_test_diff}"
        )

    # Train-frequency baseline with alphabetical tie-breaking via shared rank_scores.
    train_counts = Counter(y_train)
    baseline_probs = np.array(
        [train_counts[c] / len(y_train) for c in classes],
        dtype=np.float64,
    )
    baseline_val_matrix = np.tile(baseline_probs, (len(splits["validation"]), 1))
    baseline_test_matrix = np.tile(baseline_probs, (len(splits["test"]), 1))

    metrics = {
        "schema_version": SUPPORTED_SCHEMA_VERSION,
        "model_kind": "logistic_regression",
        "hyperparameters": {"alpha": 1.0, "solver": "lbfgs", "max_iter": 1000, "l1_ratio": 0.0},
        "dataset_sha256": dataset_hash,
        "seed": int(vocab.raw_profiles["seed"]),
        "package_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "split_counts": {
            "train": len(splits["train"]),
            "validation": len(splits["validation"]),
            "test": len(splits["test"]),
            "total": sum(len(v) for v in splits.values()),
        },
        "export_parity_max_abs_diff": {
            "validation": max_val_diff,
            "test": max_test_diff,
        },
        "validation": evaluate_predictions(splits["validation"], classes, exported_val_probs),
        "test": evaluate_predictions(splits["test"], classes, exported_test_probs),
        "bayes_ceiling": {
            "validation_top1": compute_bayes_ceiling(splits["validation"], profiles_path),
            "test_top1": compute_bayes_ceiling(splits["test"], profiles_path),
        },
        "baseline_validation": evaluate_predictions(splits["validation"], classes, baseline_val_matrix),
        "baseline_test": evaluate_predictions(splits["test"], classes, baseline_test_matrix),
    }

    metrics_out = Path(metrics_output_path)
    metrics_out.parent.mkdir(parents=True, exist_ok=True)
    metrics_out.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return metrics


def main() -> None:
    metrics = train_and_export()
    val = metrics["validation"]
    tst = metrics["test"]
    base_tst = metrics["baseline_test"]
    print(f"Trained {metrics['model_kind']} (dataset sha256: {metrics['dataset_sha256'][:12]}...)")
    print(
        f"  Validation (n={val['size']}): top1={val['top1_accuracy']:.4f}, "
        f"top3={val['top3_accuracy']:.4f}, macro_f1={val['macro_f1']:.4f}, ece={val['ece_5bin']:.4f}"
    )
    print(
        f"  Test       (n={tst['size']}): top1={tst['top1_accuracy']:.4f}, "
        f"top3={tst['top3_accuracy']:.4f}, macro_f1={tst['macro_f1']:.4f}, ece={tst['ece_5bin']:.4f}"
    )
    print(
        f"  Baseline   (n={base_tst['size']}): top1={base_tst['top1_accuracy']:.4f}, "
        f"top3={base_tst['top3_accuracy']:.4f}, macro_f1={base_tst['macro_f1']:.4f}"
    )
    print(
        f"  Export parity max |diff|: val={metrics['export_parity_max_abs_diff']['validation']:.2e}, "
        f"test={metrics['export_parity_max_abs_diff']['test']:.2e}"
    )
    print(f"Wrote {DEFAULT_MODEL_PATH} and {DEFAULT_METRICS_PATH}")


if __name__ == "__main__":
    main()
