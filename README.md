# HealthTrack AI

HealthTrack AI is a local, patient-facing educational symptom-checker demo built with Flask and scikit-learn. A user selects or types symptom names, submits the form once, views three ranked condition suggestions with model confidence scores, and can download the result as a JSON file.

> **Disclaimer:** This educational demo uses fictional training data. Results are informational only and are not a diagnosis or medical advice. Consult a qualified healthcare provider about your symptoms.
>
> **Emergency notice:** If you think you may be having a medical emergency, call your local emergency number now (for example, `112` in India).

---

## Setup and Run

Requires **Python 3.13** (`3.13.2` tested). A fresh clone includes `data/cases.csv` and `data/profiles.json`. No external API keys or secrets are needed.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.train
python -m flask --app healthtrack run
```

On POSIX shells, activate with `source .venv/bin/activate`. Then open `http://127.0.0.1:5000`.

---

## Use the App

### Example 1: Valid symptoms (`stuffy nose, sneezing, itchy eyes`)

1. Open `http://127.0.0.1:5000`.
2. Enter `stuffy nose, sneezing, itchy eyes` in the text box (or check **Congestion**, **Itchy eyes**, **Sneezing**) and click **Check symptoms**.
3. The results page displays:
   - **Recognized symptoms:** `Congestion, Itchy eyes, Sneezing`
   - **1. Seasonal allergies** — Model confidence: `99.4%`
   - **2. Common cold** — Model confidence: `0.3%`
   - **3. Influenza-like illness** — Model confidence: `0.1%`
4. Click **Save results** to download `healthtrack-results.json`:

```json
{
  "schema_version": 1,
  "model_kind": "logistic_regression",
  "dataset_sha256": "abf5477bc92b9797d5a919a3cbb1205ee543ce2e3033dd8cc89d8de4b74bf959",
  "recognized_symptoms": ["Congestion", "Itchy eyes", "Sneezing"],
  "unrecognized_count": 0,
  "predictions": [
    { "condition": "Seasonal allergies", "confidence": 0.9944327060867395, "confidence_percent": 99.4 },
    { "condition": "Common cold", "confidence": 0.002754494666099674, "confidence_percent": 0.3 },
    { "condition": "Influenza-like illness", "confidence": 0.0009791978214703596, "confidence_percent": 0.1 }
  ]
}
```

### Example 2: Empty submission
Submitting with no checkboxes selected and empty/whitespace/delimiter-only text returns HTTP `422` and displays:
> `Please enter at least one symptom`

### Example 3: Unrecognized input (`xyzzy` or `purple umbrella`)
Submitting only unrecognized terms returns HTTP `422` and displays:
> `Unable to predict conditions at this time`

### Example 4: Emergency phrase (`chest pain`)
Entering an emergency token (`chest pain`, `severe chest pain`, `difficulty breathing`, or `severe difficulty breathing`) suppresses model scoring and displays the urgent-help notice (`HTTP 200`).

---

## Architecture and Decisions

```mermaid
flowchart LR
  subgraph Offline["Offline, run once"]
    P["data/profiles.json"] --> G["scripts/generate.py"]
    G --> C["data/cases.csv"]
    C --> T["scripts/train.py"]
    T --> A["artifacts/model.json"]
    T --> M["artifacts/metrics.json"]
  end
  subgraph Runtime["Flask process"]
    F["Browser form"] -->|"POST /check"| R["routes.check"]
    R --> I["input.parse_symptoms"]
    I -->|"emergency token"| U["200 urgency state, no scoring"]
    I -->|"no recognized symptoms"| E["422 unable to predict"]
    I -->|"recognized IDs"| Q["model.predict_top3"]
    Q --> K["ranking.rank_scores"]
    K --> RP["report.build_report"]
    RP --> H["results.html"]
    H -->|"Save results"| J["healthtrack-results.json"]
  end
  A -.->|"loaded and validated at startup"| Q
```

- **One-way dependency layers:** `routes` → `input` / `safety` → `model` / `ranking` → `report`. The ML layer never imports Flask.
- **Centralized error handling:** `healthtrack/config.py` defines `ERROR_TABLE` mapping error codes (`EMPTY_INPUT`, `UNMAPPED`, `TOO_LONG`, `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_MEDIA`, `PREDICTION_UNAVAILABLE`, `INTERNAL_ERROR`) to exact HTTP status codes and required messages. `create_app` registers centralized Flask error handlers for `InputError`, `PredictionUnavailable`, `413`, `415`, and `500`.
- **Safe JSON model artifact:** Weights and intercepts are exported to UTF-8 `artifacts/model.json` (`schema_version=1`) instead of `pickle`/`joblib`. `healthtrack/artifact.py` validates schema version, feature order against `data/profiles.json`, matrix dimensions, and finiteness at startup.
- **Shared ranking contract:** Both offline evaluation (`scripts/train.py`) and live inference (`healthtrack/model.py`) call `healthtrack/ranking.py::rank_scores`, sorting by descending probability then ascending label.
- **Stateless save:** `results.html` embeds the canonical `report.py` dictionary as JSON; `save.js` downloads it client-side as a UTF-8 Blob without storing patient input on the server.

---

## Data and Training

- **Generator (`python -m scripts.generate`):** Reads `data/profiles.json` (`seed=42`, 6 fictional conditions, 19 canonical symptoms, `noise_prob=0.15`). Generates `720` rows (`120` per condition, `426` unique symptom sets) and assigns `train` (`432`), `validation` (`144`), and `test` (`144`) via 5-fold `StratifiedGroupKFold` grouped on `group_id` so no symptom set crosses split boundaries.
- **Trainer (`python -m scripts.train`):** Fits `LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000, l1_ratio=0.0)` on `train` only, treats `ConvergenceWarning`/`DeprecationWarning`/`FutureWarning` as errors, verifies `0.00e+00` max absolute probability difference (`<= 1e-8`) against `scikit-learn` on held-out splits, and writes `artifacts/model.json` and `artifacts/metrics.json`.

---

## Evaluation and Limitations

All results below are measured on **fictional synthetic data** generated from `data/profiles.json` (`dataset_sha256`: `abf5477bc92b9797d5a919a3cbb1205ee543ce2e3033dd8cc89d8de4b74bf959`). They measure model fit to the synthetic rules and do not represent clinical accuracy.

| Split | Size | Unique Sets | Top-1 Accuracy | Top-3 Accuracy | Macro F1 | 5-Bin ECE | Bayes Ceiling (Top-1) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Validation | 144 | 84 | `0.6806` | `1.0000` | `0.6839` | `0.0741` | `0.7639` |
| Test | 144 | 83 | `0.7639` | `1.0000` | `0.7671` | `0.0610` | `0.7431` |
| Train-Frequency Baseline (Test) | 144 | 83 | `0.1667` | `0.5000` | `0.0476` | `0.0000` | — |

- **Why Top-1 is ~76%:** `scripts/generate.py::true_posterior` computes the analytical Bayes-optimal ceiling from `data/profiles.json` (`0.7639` on validation, `0.7431` on test). Overlapping symptom pools (e.g., `Common cold` vs. `Seasonal allergies`, or `Migraine` vs. `Tension-type headache`) create irreducible ambiguity when only 1–2 symptoms are present, while `Top-3 Accuracy` reaches `1.0000` on both held-out splits.
- **Test Top-1 Accuracy by Symptom Count:** 1 symptom: `6/13` (`0.4615`), 2 symptoms: `20/31` (`0.6452`), 3 symptoms: `30/34` (`0.8824`), 4 symptoms: `38/49` (`0.7755`), 5 symptoms: `12/13` (`0.9231`), 6 symptoms: `4/4` (`1.0000`).
- **Test Reliability Bins (`n=144`):** `[0.0, 0.2)`: `0`, `[0.2, 0.4)`: `8`, `[0.4, 0.6)`: `37`, `[0.6, 0.8)`: `30`, `[0.8, 1.0]`: `69`.
- **Inspected Error Case (`mock-0046`):** Symptoms `congestion, cough, fatigue, runny_nose, sneezing` (true label `Common cold`) were ranked `Seasonal allergies` (`61.4%`), `Common cold` (`38.0%`), `Influenza-like illness` (`0.5%`).

---

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

- **Result:** `40 passed in 0.87s`, `95.91%` statement coverage on `healthtrack/` (gate: `85%`), zero warnings (`FutureWarning` and `DeprecationWarning` configured as errors in `pyproject.toml`).

---

## AI Usage

| Tool used | Work it touched | What I verified or changed |
|---|---|---|
| Google Antigravity (Gemini) | Project scaffolding, dataset generator, training/evaluation pipeline, Flask routes, templates, and pytest suite | Verified all generated files against `PLAN2.md`, ran `scripts.generate` and `scripts.train` in a clean Python `3.13.2` venv, audited metrics independently, and executed `pytest` (`40 passed`, `95.91%` coverage). |

---

## Demo and Submission

- **Repository:** `https://github.com/ASHMEET555/healthtrack-ai`
- **Code tour targets:** `healthtrack/model.py::Predictor.predict_top3` and `healthtrack/ranking.py::rank_scores`.
- **10-minute demo outline:**
  1. `0:00–1:00` — Overview, fictional-data disclaimer, and `GET /` symptom form.
  2. `1:00–2:00` — **M1:** Submit empty form → `422` `'Please enter at least one symptom'`.
  3. `2:00–3:30` — **M2 & S1:** Submit `stuffy nose, sneezing, itchy eyes` → `200` with 3 ranked conditions, percentages, score explanation, and **Save results** (`healthtrack-results.json`).
  4. `3:30–5:00` — **S2 & Safety:** Submit `xyzzy` (`422` `'Unable to predict conditions at this time'`), show `chest pain` urgency override (`200`, no ranking), and explain `503` missing/forced-failure handling.
  5. `5:00–7:30` — **Code tour:** Walk through `routes.py::check` → `input.py::parse_symptoms` → `model.py::predict_top3` → `ranking.py::rank_scores` → `report.py::build_report`.
  6. `7:30–10:00` — **C1 & Tests:** Show `python -m scripts.train` metrics, Bayes ceiling, and `python -m pytest` (`40 passed`, `95.91%` coverage).
