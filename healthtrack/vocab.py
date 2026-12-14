"""Canonical symptom vocabulary, aliases, and condition labels from profiles.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from healthtrack import config

DEFAULT_PROFILES_PATH = config.DATA_DIR / "profiles.json"


def id_to_label(symptom_id: str) -> str:
    """Convert a canonical symptom ID (e.g. 'runny_nose') to a display label."""
    return symptom_id.replace("_", " ").capitalize()


@dataclass(frozen=True)
class Vocabulary:
    """Immutable canonical symptom vocabulary and condition metadata."""

    features: tuple[str, ...]
    id_to_display: dict[str, str]
    label_to_id: dict[str, str]
    aliases: dict[str, str]
    conditions: tuple[str, ...]
    raw_profiles: dict

    @property
    def form_choices(self) -> list[tuple[str, str]]:
        """Return alphabetized (symptom_id, display_label) pairs for form rendering."""
        return [(fid, self.id_to_display[fid]) for fid in self.features]


@lru_cache(maxsize=4)
def load_vocabulary(path: Path | str = DEFAULT_PROFILES_PATH) -> Vocabulary:
    """Load and validate the canonical vocabulary from profiles.json."""
    profiles_path = Path(path)
    with profiles_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    features = tuple(data["features"])
    if list(features) != sorted(set(features)):
        raise ValueError("profiles.json features must be unique and sorted lexicographically")

    id_to_display = {fid: id_to_label(fid) for fid in features}
    label_to_id = {fid.replace("_", " "): fid for fid in features}

    aliases: dict[str, str] = {}
    for alias, target in data.get("aliases", {}).items():
        if target not in id_to_display:
            raise ValueError(f"Alias {alias!r} maps to unknown feature {target!r}")
        aliases[alias.casefold()] = target

    conditions = tuple(data["conditions"].keys())
    return Vocabulary(
        features=features,
        id_to_display=id_to_display,
        label_to_id=label_to_id,
        aliases=aliases,
        conditions=conditions,
        raw_profiles=data,
    )
