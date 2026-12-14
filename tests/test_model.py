"""Dataset integrity and ML model tests for HealthTrack AI."""

import csv
from collections import Counter

from healthtrack import config
from healthtrack.vocab import load_vocabulary
from scripts.generate import CSV_FIELDS, DEFAULT_OUTPUT_PATH, generate_cases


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

    # Every split must support all six conditions
    for sp, counts in split_conditions.items():
        assert set(counts.keys()) == expected_conditions, f"Missing conditions in {sp}"
        assert all(c > 0 for c in counts.values())

    # No group_id may cross split boundaries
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
