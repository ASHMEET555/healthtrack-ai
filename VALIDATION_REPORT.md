# HealthTrack AI — Validation & Audit Report

**Audit Date:** 2026-12-14  
**Repository State:** Phases 1–8 complete on `main` (re-audit after resolving all prior FAIL/UNVERIFIED items)

---

## 1. Summary Table

| Check | Status | One-line Evidence |
|---|---|---|
| **A1** | PASS | Fresh Python 3.13.2 venv installed `requirements.txt`; `pip check` reported `No broken requirements found.` |
| **A2** | PASS | Locked versions verified: `Flask==3.1.3`, `scikit-learn==1.10.0`, `numpy==2.5.5`, `pytest==9.2.0` |
| **A3** | PASS | Regenerated `data/cases.csv` after deleting `artifacts/`; SHA-256 `abf5477bc92b9797d5a919a3cbb1205ee543ce2e3033dd8cc89d8de4b74bf959` matched |
| **A4** | PASS | `python -m scripts.train` exited `0` with zero `FutureWarning`, `DeprecationWarning`, or `ConvergenceWarning` |
| **A5** | PASS | `artifacts/metrics.json` matched: val top-1 `0.6806`, test top-1 `0.7639`, top-3 `1.0000`, macro F1 `0.7671`, ECE `0.0610` |
| **B1** | PASS | Zero group overlap between `train` (259 groups), `validation` (84 groups), and `test` (83 groups) |
| **B2** | PASS | Split sizes verified: `train=432`, `validation=144`, `test=144` |
| **B3** | PASS | `splits["test"]` is only read in `scripts/train.py` during final evaluation and parity check |
| **B4** | PASS | `clf.fit(X_train, y_train)` in `scripts/train.py` uses only `splits["train"]` |
| **B5** | PASS | Train-frequency baseline in `scripts/train.py` uses only `y_train` (`Counter(y_train)`) |
| **C1** | PASS | Standalone script in `%TEMP%\audit_bce.py` matched `metrics.json` within `4.88e-07` (`< 1e-6`) |
| **C2** | PASS | 5-bin ECE formula `[0,0.2)...[0.8,1.0]` with `1.0` inclusive matches `compute_ece_5bin` |
| **C3** | PASS | Test reliability bin counts `[0, 8, 37, 30, 69]` sum to `144` |
| **D1** | PASS | Max abs diff vs `sklearn` `predict_proba` is `0.000e+00` on val, test, and 100 random binary rows (`<= 1e-8`) |
| **D2** | PASS | `load_artifact` rejected wrong schema_version, wrong dimensions, NaN/Inf weights, and reordered features |
| **E1** | PASS | `scripts/generate.py::true_posterior` computes analytical Bayes ceiling from `data/profiles.json`: val `0.7639`, test `0.7431` |
| **E2** | PASS | Test top-1 accuracy computed by symptom count (1: 6/13, 2: 20/31, 3: 30/34, 4: 38/49, 5: 12/13, 6: 4/4) |
| **E3** | PASS | Top 5 confusion pairs extracted for validation and test splits |
| **E4** | PASS | `README.md` states all results come from fictional synthetic data and reports accuracy as measured |
| **F1** | PASS | Empty POST `/check` returned `422` and `Please enter at least one symptom` in pytest and `curl.exe` |
| **F2** | PASS | Unmapped input `xyzzy` returned `422` and `Unable to predict conditions at this time` in pytest and `curl.exe` |
| **F3** | PASS | `test_forced_failure_returns_503` monkeypatches `predict_top3` to raise `PredictionUnavailable`; returns `503` + exact message |
| **F4** | PASS | Valid symptoms (`fever&cough`, `stuffy nose, sneezing, itchy eyes`) returned `200` with 3 conditions and `Model confidence` % |
| **F5** | PASS | `results.html` embeds `#report-data` JSON matching displayed conditions/scores; `save.js` downloads `healthtrack-results.json` |
| **F6** | PASS | Emergency phrase `chest pain` returned `200` urgency state with no ranked conditions in pytest and `curl.exe` |
| **F7** | PASS | Exact disclaimer rendered via `base.html` on `form.html`, `results.html`, and `urgency.html` |
| **F8** | PASS | Only hit for `diagnosis` in templates/`README.md` is `"not a diagnosis"` inside the required disclaimer |
| **G1** | PASS | `POST /check` > 8 KiB returned `413` with `"Please shorten your symptom list"` in pytest and `curl.exe` |
| **G2** | PASS | `<script>alert(1)</script>` escaped as `&lt;script&gt;alert(1)&lt;/script&gt;` in HTML response |
| **G3** | PASS | `MAX_CONTENT_LENGTH`, `MAX_FORM_MEMORY_SIZE`, and `MAX_FORM_PARTS` are all set in `create_app` |
| **G4** | PASS | No runtime `pickle`, `joblib`, `eval(`, or `exec(` calls in `healthtrack/` or `scripts/` |
| **G5** | PASS | No API keys, tokens, or `.env` files in repo; `.gitignore` covers `artifacts/`, `.env`, and `.env.*` |
| **G6** | PASS | Flask `run` defaults to `127.0.0.1:5000`; no `0.0.0.0` host binding in codebase |
| **H1** | PASS | `python -m pytest` passed `40` tests, `95.91%` coverage (`>= 85%`), zero warnings |
| **H2** | PASS | `pyproject.toml` sets `filterwarnings` to `error` for `FutureWarning` and `DeprecationWarning` |
| **H3** | PASS | All requirements (M1, M2, S1, S2, urgency, 413, 415, XSS) mapped to passing tests in `test_input.py`, `test_model.py`, `test_routes.py` |
| **I1** | PASS | All commits on `main` use descriptive Conventional Commit messages; zero `fix`/`update`/`wip` commits |
| **I2** | PASS | `git ls-files artifacts/` and `git ls-files` for `.pyc`/`__pycache__` returned empty |
| **I3** | PASS | `README.md` includes setup, run, training, example I/O, architecture decisions, and `AI usage` naming real tools |
| **I4** | PASS | Every number in `README.md` matches `artifacts/metrics.json` |
| **J1** | PASS | `healthtrack/model.py::predict_top3` and `healthtrack/ranking.py::rank_scores` exist with exact names |
| **J2** | PASS | 10-minute demo outline in `README.md` maps all requirements to verified live app behavior |

---

## 2. FAIL Items

None (`0` FAIL).

## 3. UNVERIFIED Items

None (`0` UNVERIFIED).

---

## 4. Measured Results (from `artifacts/metrics.json`)

- **Model:** `LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000, l1_ratio=0.0)`
- **Dataset SHA-256:** `abf5477bc92b9797d5a919a3cbb1205ee543ce2e3033dd8cc89d8de4b74bf959` (`seed=42`, 720 rows)

| Split | Size | Unique Sets | Top-1 Accuracy | Top-3 Accuracy | Macro F1 | 5-Bin ECE | Bayes Ceiling (Top-1) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Validation | 144 | 84 | `0.680556` | `1.000000` | `0.683868` | `0.074149` | `0.763889` |
| Test | 144 | 83 | `0.763889` | `1.000000` | `0.767139` | `0.061023` | `0.743056` |
| Baseline (Test) | 144 | 83 | `0.166667` | `0.500000` | `0.047619` | `0.000000` | — |

**Test Top-1 Accuracy by Symptom Count (E2):** `1`: `6/13` (`0.4615`), `2`: `20/31` (`0.6452`), `3`: `30/34` (`0.8824`), `4`: `38/49` (`0.7755`), `5`: `12/13` (`0.9231`), `6`: `4/4` (`1.0000`).

**Top 5 Confusion Pairs (E3):**
- **Validation:** `Tension-type headache -> Migraine` (9), `Common cold -> Seasonal allergies` (8), `Seasonal allergies -> Common cold` (7), `Influenza-like illness -> Common cold` (6), `Gastroenteritis -> Migraine` (5)
- **Test:** `Gastroenteritis -> Migraine` (11), `Common cold -> Seasonal allergies` (5), `Influenza-like illness -> Common cold` (5), `Seasonal allergies -> Common cold` (4), `Tension-type headache -> Migraine` (4)

---

## 5. Verdict

**Ready to submit.** All 39 audit checks pass with zero failures and zero unverified items: the dataset and model are reproducible with exact `0.00e+00` JSON export parity, the analytical Bayes ceiling (`0.7639` val / `0.7431` test) explains the overlapping-symptom accuracy bound, all required user-facing behaviors and error strings are wired and verified via `curl.exe` and `pytest` (`40 passed`, `95.91%` coverage, zero warnings), and `README.md` documents the verified numbers and demo outline.
