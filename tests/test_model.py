"""Dataset integrity, training round-trip, ranking, and model failure tests."""

import csv
import json
from collections import Counter

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression

from healthtrack import config
from healthtrack.artifact import load_artifact
from healthtrack.errors import PredictionUnavailable
from healthtrack.model import load_predictor
from healthtrack.ranking import rank_scores
from healthtrack.vocab import load_vocabulary
from scripts.generate import CSV_FIELDS, DEFAULT_OUTPUT_PATH, generate_cases
from scripts.train import build_feature_matrix, load_and_validate_cases, train_and_export


# ---------------------------------------------------------------------------
# Phase 2: Dataset Integrity Tests
# ---------------------------------------------------------------------------


def test_dataset_generation_is_deterministic(tmp_path):
    """Regenerating twice produces byte-identical CSV output matching committed cases.csv."""
    out1 = tmp_path / "cases1.csv"
    out2 = tmp_path / "cases2.csv"
    generate_cases(output_path=out1)
    generate_cases(output_path=out2)

    content1 = out1.read_bytes()
    content2 = out2.read_bytes()
    assert content1 == content2
    assert content1 == DEFAULT_OUTPUT_PATH.read_bytes()


def test_committed_dataset_integrity():
    """Committed cases.csv meets schema, vocabulary, label support, and group isolation rules."""
    vocab = load_vocabulary()
    feature_set = set(vocab.features)
    expected_conditions = set(vocab.conditions)
    assert len(expected_conditions) == 6
    assert len(vocab.features) == 19

    with DEFAULT_OUTPUT_PATH.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert tuple(reader.fieldnames or ()) == CSV_FIELDS
        rows = list(reader)

    assert len(rows) == 720

    case_ids = [r["case_id"] for r in rows]
    assert len(set(case_ids)) == 720

    split_groups: dict[str, set[str]] = {"train": set(), "validation": set(), "test": set()}
    split_conditions: dict[str, Counter[str]] = {
        "train": Counter(),
        "validation": Counter(),
        "test": Counter(),
    }

    for row in rows:
        symptoms = row["symptom_ids"].split("|")
        assert len(symptoms) >= 1
        assert symptoms == sorted(set(symptoms))
        assert set(symptoms).issubset(feature_set)
        assert row["group_id"] == row["symptom_ids"]
        assert row["condition"] in expected_conditions
        assert row["split"] in split_groups

        split_groups[row["split"]].add(row["group_id"])
        split_conditions[row["split"]][row["condition"]] += 1

    for sp, counts in split_conditions.items():
        assert set(counts.keys()) == expected_conditions, f"Missing conditions in {sp}"
        assert all(c > 0 for c in counts.values())

    assert split_groups["train"].isdisjoint(split_groups["validation"])
    assert split_groups["train"].isdisjoint(split_groups["test"])
    assert split_groups["validation"].isdisjoint(split_groups["test"])


def test_vocabulary_aliases_resolve_to_known_features():
    """All configured aliases map to canonical feature IDs."""
    vocab = load_vocabulary(config.DATA_DIR / "profiles.json")
    assert set(vocab.aliases.values()).issubset(set(vocab.features))
    assert vocab.aliases["stuffy nose"] == "congestion"
    assert vocab.aliases["tiredness"] == "fatigue"
    assert vocab.aliases["throwing up"] == "vomiting"
    assert vocab.aliases["head ache"] == "headache"
    assert vocab.aliases["headach"] == "headache"


# ---------------------------------------------------------------------------
# Phase 3: Training Round-Trip, Ranking & Model Contract Tests
# ---------------------------------------------------------------------------


def test_training_round_trip(tmp_path):
    """Fit, export, reload, and verify exact probability parity with sklearn (atol=1e-8)."""
    model_path = tmp_path / "model.json"
    metrics_path = tmp_path / "metrics.json"
    metrics = train_and_export(model_output_path=model_path, metrics_output_path=metrics_path)

    assert model_path.exists()
    assert metrics_path.exists()
    assert metrics["export_parity_max_abs_diff"]["validation"] <= 1e-8
    assert metrics["export_parity_max_abs_diff"]["test"] <= 1e-8

    vocab = load_vocabulary()
    splits = load_and_validate_cases(DEFAULT_OUTPUT_PATH, vocab)
    X_train = build_feature_matrix(splits["train"], vocab.features)
    y_train = [r["condition"] for r in splits["train"]]
    X_test = build_feature_matrix(splits["test"], vocab.features)

    clf = LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000).fit(X_train, y_train)
    sklearn_probs = clf.predict_proba(X_test)

    loaded = load_predictor(model_path, vocab=vocab)
    exported_probs = loaded.predict_proba_matrix(X_test)

    assert exported_probs.shape == (len(splits["test"]), 6)
    assert np.all(np.isfinite(exported_probs))
    assert np.all(exported_probs >= 0.0)
    assert np.all(exported_probs <= 1.0)
    assert np.allclose(np.sum(exported_probs, axis=1), 1.0, atol=1e-8)
    assert np.allclose(exported_probs, sklearn_probs, atol=1e-8)

    # Top-3 selection preserves original full-distribution probabilities (no re-normalization)
    sample_symptoms = splits["test"][0]["symptom_ids"].split("|")
    full_row = loaded.predict_proba_row(sample_symptoms)
    top3 = loaded.predict_top3(sample_symptoms)
    assert len(top3) == 3
    assert len({r["condition"] for r in top3}) == 3
    class_to_prob = dict(zip(loaded.classes, full_row.tolist()))
    for item in top3:
        assert item["confidence"] == pytest.approx(class_to_prob[item["condition"]], abs=1e-12)


def test_symptoms_change_ranking(predictor):
    """Distinct symptom profiles produce meaningfully different top-ranked conditions."""
    allergy_top3 = predictor.predict_top3(["runny_nose", "sneezing", "itchy_eyes"])
    migraine_top3 = predictor.predict_top3(["headache", "light_sensitivity", "sound_sensitivity"])
    gi_top3 = predictor.predict_top3(["diarrhea", "vomiting", "abdominal_cramps"])

    assert allergy_top3[0]["condition"] == "Seasonal allergies"
    assert migraine_top3[0]["condition"] == "Migraine"
    assert gi_top3[0]["condition"] == "Gastroenteritis"
    assert allergy_top3[0]["condition"] != migraine_top3[0]["condition"]
    assert all(0.0 <= r["confidence"] <= 1.0 for r in allergy_top3)


def test_rank_scores_tie_breaking_crossing_third_place():
    """Equal scores break ties alphabetically, including when a tie crosses 3rd place."""
    classes = ["Zeta", "Beta", "Alpha", "Gamma", "Delta", "Epsilon"]
    # Zeta=0.40 (1st), Beta/Alpha/Gamma/Delta all tied at 0.15 (2nd, 3rd, 4th, 5th)
    probs = [0.40, 0.15, 0.15, 0.15, 0.15, 0.00]
    ranked = rank_scores(classes, probs, top_k=3)

    assert [r["condition"] for r in ranked] == ["Zeta", "Alpha", "Beta"]
    assert [r["confidence"] for r in ranked] == [0.40, 0.15, 0.15]


@pytest.mark.parametrize(
    "classes,probs",
    [
        (["A", "B"], [0.5, 0.5]),  # fewer than 3 classes
        (["A", "B", "C"], [0.5, 0.5]),  # length mismatch
        (["A", "A", "B"], [0.4, 0.4, 0.2]),  # duplicate labels
        (["A", "B", "C"], [float("nan"), 0.5, 0.5]),  # NaN
        (["A", "B", "C"], [-0.1, 0.6, 0.5]),  # negative probability
        (["A", "B", "C"], [0.4, 0.4, 0.4]),  # sum != 1
        (["A", "B", "C"], [True, 0.0, 0.0]),  # boolean probability
    ],
)
def test_rank_scores_rejects_invalid_distributions(classes, probs):
    """Invalid class lists or probability distributions raise PredictionUnavailable."""
    with pytest.raises(PredictionUnavailable):
        rank_scores(classes, probs, top_k=3)


# ---------------------------------------------------------------------------
# Phase 3: Model Artifact & Inference Failure Mode Tests
# ---------------------------------------------------------------------------


def _read_valid_artifact_dict(trained_artifacts) -> dict:
    return json.loads(trained_artifacts["model_path"].read_text(encoding="utf-8"))


def test_missing_and_corrupt_artifacts_raise_unavailable(tmp_path):
    """Missing file, invalid JSON, and non-dict root all raise PredictionUnavailable."""
    vocab = load_vocabulary()

    with pytest.raises(PredictionUnavailable):
        load_artifact(tmp_path / "does_not_exist.json", vocab.features, vocab.conditions)

    corrupt = tmp_path / "corrupt.json"
    corrupt.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(PredictionUnavailable):
        load_artifact(corrupt, vocab.features, vocab.conditions)

    list_root = tmp_path / "list_root.json"
    list_root.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(PredictionUnavailable):
        load_artifact(list_root, vocab.features, vocab.conditions)


def test_incompatible_artifact_mutations_raise_unavailable(tmp_path, trained_artifacts):
    """Every schema, vocabulary, dimension, or finiteness violation raises PredictionUnavailable."""
    vocab = load_vocabulary()
    base = _read_valid_artifact_dict(trained_artifacts)

    def _check_mutation(mutator, name):
        mutated = json.loads(json.dumps(base))
        mutator(mutated)
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps(mutated), encoding="utf-8")
        with pytest.raises(PredictionUnavailable):
            load_artifact(p, expected_features=vocab.features, expected_conditions=vocab.conditions)

    # Incompatible schema version (int and bool)
    _check_mutation(lambda d: d.__setitem__("schema_version", 2), "bad_version")
    _check_mutation(lambda d: d.__setitem__("schema_version", True), "bool_version")

    # Unsupported model_kind & missing dataset_sha256
    _check_mutation(lambda d: d.__setitem__("model_kind", "random_forest"), "bad_kind")
    _check_mutation(lambda d: d.__setitem__("dataset_sha256", ""), "empty_hash")

    # Duplicate labels
    _check_mutation(
        lambda d: d.__setitem__("classes", [d["classes"][0]] * len(d["classes"])),
        "dup_classes",
    )

    # Swapped feature order (first two entries swapped)
    def _swap_features(d):
        d["features"][0], d["features"][1] = d["features"][1], d["features"][0]

    _check_mutation(_swap_features, "swapped_features")

    # Wrong coefficient width
    _check_mutation(
        lambda d: d.__setitem__("coefficients", [row[:-1] for row in d["coefficients"]]),
        "wrong_coef_width",
    )

    # Wrong intercept length
    _check_mutation(lambda d: d.__setitem__("intercepts", d["intercepts"][:-1]), "wrong_intercept")

    # Non-finite parameter (NaN / Inf written via raw JSON)
    nan_path = tmp_path / "nan_coef.json"
    nan_dict = json.loads(json.dumps(base))
    nan_dict["coefficients"][0][0] = float("nan")
    nan_path.write_text(json.dumps(nan_dict, allow_nan=True), encoding="utf-8")
    with pytest.raises(PredictionUnavailable):
        load_artifact(nan_path, vocab.features, vocab.conditions)


def test_malformed_inference_inputs_raise_unavailable(predictor):
    """Malformed vectors, NaNs, empty symptom sets, or unknown IDs raise PredictionUnavailable."""
    with pytest.raises(PredictionUnavailable):
        predictor.vectorize([])

    with pytest.raises(PredictionUnavailable):
        predictor.vectorize(["purple_umbrella"])

    with pytest.raises(PredictionUnavailable):
        predictor.predict_proba_matrix(np.zeros((19,)))  # 1D instead of 2D

    with pytest.raises(PredictionUnavailable):
        predictor.predict_proba_matrix(np.zeros((1, 5)))  # wrong feature count

    bad_row = np.zeros((1, len(predictor.features)))
    bad_row[0, 0] = float("nan")
    with pytest.raises(PredictionUnavailable):
        predictor.predict_proba_matrix(bad_row)
