"""Generate reproducible mock symptom cases with grouped train/val/test splits.

Usage:
    python -m scripts.generate
"""

from __future__ import annotations

import csv
import random
from collections import Counter
from pathlib import Path

from sklearn.model_selection import StratifiedGroupKFold

from healthtrack import config
from healthtrack.vocab import DEFAULT_PROFILES_PATH, load_vocabulary

CSV_FIELDS = ("case_id", "symptom_ids", "condition", "group_id", "split")
DEFAULT_OUTPUT_PATH = config.DATA_DIR / "cases.csv"


def generate_cases(
    profiles_path: Path | str = DEFAULT_PROFILES_PATH,
    output_path: Path | str = DEFAULT_OUTPUT_PATH,
) -> list[dict[str, str]]:
    """Generate deterministic mock cases, assign grouped splits, and write CSV."""
    vocab = load_vocabulary(profiles_path)
    profiles = vocab.raw_profiles
    seed: int = int(profiles["seed"])
    cases_per_condition: int = int(profiles["cases_per_condition"])
    noise_prob: float = float(profiles["noise_prob"])
    all_features = list(vocab.features)
    feature_set = set(all_features)

    rng = random.Random(seed)
    rows: list[dict[str, str]] = []
    case_num = 0

    for condition, pools in profiles["conditions"].items():
        core = list(pools["core"])
        secondary = list(pools["secondary"])
        pool_union = set(core) | set(secondary)
        if not pool_union.issubset(feature_set):
            unknown = sorted(pool_union - feature_set)
            raise ValueError(f"Unknown symptoms in condition {condition!r}: {unknown}")
        outside = [fid for fid in all_features if fid not in pool_union]

        for _ in range(cases_per_condition):
            case_num += 1
            n_core = rng.randint(1, min(3, len(core)))
            n_sec = rng.randint(0, min(2, len(secondary)))
            chosen = set(rng.sample(core, n_core)) | set(rng.sample(secondary, n_sec))
            if outside and rng.random() < noise_prob:
                chosen.add(rng.choice(outside))

            sorted_ids = sorted(chosen)
            joined = "|".join(sorted_ids)
            rows.append(
                {
                    "case_id": f"mock-{case_num:04d}",
                    "symptom_ids": joined,
                    "condition": condition,
                    "group_id": joined,
                    "split": "",
                }
            )

    y = [row["condition"] for row in rows]
    groups = [row["group_id"] for row in rows]
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)

    fold_to_split = {0: "test", 1: "validation", 2: "train", 3: "train", 4: "train"}
    assigned = 0
    for fold_idx, (_, test_idx) in enumerate(sgkf.split(rows, y, groups)):
        split_name = fold_to_split[fold_idx]
        for idx in test_idx:
            rows[idx]["split"] = split_name
            assigned += 1

    if assigned != len(rows) or any(not r["split"] for r in rows):
        raise RuntimeError("Failed to assign a split to every generated row")

    _validate_splits(rows, expected_conditions=set(vocab.conditions))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    return rows


def _validate_splits(rows: list[dict[str, str]], expected_conditions: set[str]) -> None:
    """Assert split invariants: full label support per split and no group leakage."""
    split_groups: dict[str, set[str]] = {"train": set(), "validation": set(), "test": set()}
    split_labels: dict[str, Counter[str]] = {
        "train": Counter(),
        "validation": Counter(),
        "test": Counter(),
    }

    for row in rows:
        sp = row["split"]
        split_groups[sp].add(row["group_id"])
        split_labels[sp][row["condition"]] += 1

    for sp, counts in split_labels.items():
        missing = expected_conditions - set(counts.keys())
        if missing:
            raise RuntimeError(f"Split {sp!r} is missing condition support: {sorted(missing)}")

    splits = list(split_groups.keys())
    for i in range(len(splits)):
        for j in range(i + 1, len(splits)):
            overlap = split_groups[splits[i]] & split_groups[splits[j]]
            if overlap:
                raise RuntimeError(
                    f"Group leakage detected between {splits[i]} and {splits[j]}: {len(overlap)} groups"
                )


def main() -> None:
    rows = generate_cases()
    split_counts = Counter(r["split"] for r in rows)
    unique_groups = len({r["group_id"] for r in rows})
    print(f"Generated {len(rows)} rows ({unique_groups} unique symptom sets) -> {DEFAULT_OUTPUT_PATH}")
    for split_name in ("train", "validation", "test"):
        cond_counts = Counter(r["condition"] for r in rows if r["split"] == split_name)
        print(f"  {split_name}: {split_counts[split_name]} rows | {dict(sorted(cond_counts.items()))}")


if __name__ == "__main__":
    main()
