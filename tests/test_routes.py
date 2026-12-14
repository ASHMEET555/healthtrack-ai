"""End-to-end HTTP route, error handling, security, and save-payload tests."""

import json
import re

import pytest

from healthtrack import config, create_app
from healthtrack.errors import PredictionUnavailable


def _extract_embedded_report(html: str) -> dict:
    match = re.search(
        r'<script id="report-data" type="application/json">(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert match is not None, "Embedded JSON report script tag not found"
    return json.loads(match.group(1))


def test_get_landing_returns_200(client):
    """GET / renders the landing page with problem, solution, metrics, and CTA to /checker."""
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "HealthTrack AI" in html
    assert "The problem we solved" in html
    assert "Interactive 4-stage architecture" in html
    assert "76.4%" in html
    assert "/checker" in html
    assert config.DISCLAIMER_TEXT in html
    assert resp.headers.get("Cache-Control") == "no-store"


def test_get_form_returns_200(client):
    """GET /checker renders the symptom form with safety and disclaimer copy."""
    resp = client.get("/checker")
    assert resp.status_code == 200
    assert b"Check your symptoms" in resp.data
    assert b"Check symptoms" in resp.data
    assert config.DISCLAIMER_TEXT.encode() in resp.data
    assert resp.headers.get("Cache-Control") == "no-store"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"symptoms_text": ""},
        {"symptoms_text": "   \t\n  "},
        {"symptoms_text": " , ; \n "},
    ],
)
def test_blank_form_shows_exact_error(client, payload):
    """M1: Submitting empty, whitespace, or delimiter-only input returns 422 and exact message."""
    resp = client.post("/check", data=payload)
    assert resp.status_code == 422
    assert config.MSG_EMPTY_SYMPTOMS.encode() in resp.data
    assert resp.headers.get("Cache-Control") == "no-store"


def test_result_page_and_embedded_json_report(client):
    """M2 & S1: Valid symptoms return 200, three ranked conditions, percentages, disclaimer, and save JSON."""
    resp = client.post(
        "/check",
        data={"symptoms_text": "stuffy nose, sneezing, itchy eyes"},
    )
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Potential conditions" in html
    assert "Seasonal allergies" in html
    assert "Save results" in html
    assert config.DISCLAIMER_TEXT in html
    assert config.SCORE_EXPLANATION_TEXT in html
    assert resp.headers.get("Cache-Control") == "no-store"

    report = _extract_embedded_report(html)
    assert report["schema_version"] == 1
    assert len(report["predictions"]) == 3
    assert len({p["condition"] for p in report["predictions"]}) == 3
    for pred in report["predictions"]:
        assert pred["condition"] in html
        assert f"{pred['confidence_percent']:.1f}%" in html


def test_unknown_form_returns_422_unable_to_predict(client):
    """S2: Non-empty unrecognized input returns 422 and exact unavailable message."""
    resp = client.post("/check", data={"symptoms_text": "xyzzy"})
    assert resp.status_code == 422
    assert config.MSG_UNABLE_TO_PREDICT.encode() in resp.data
    assert b"Potential conditions" not in resp.data


def test_missing_model_returns_503_while_form_remains_200(tmp_path):
    """S2: Missing model keeps GET / at 200 while POST /check returns 503."""
    broken_app = create_app(
        {
            "TESTING": True,
            "ARTIFACT_PATH": tmp_path / "missing_model.json",
        }
    )
    broken_client = broken_app.test_client()

    get_resp = broken_client.get("/")
    assert get_resp.status_code == 200

    post_resp = broken_client.post("/check", data={"symptom": ["fever"]})
    assert post_resp.status_code == 503
    assert config.MSG_UNABLE_TO_PREDICT.encode() in post_resp.data


def test_forced_failure_returns_503(app, client, monkeypatch):
    """S2: Monkeypatching predict_top3 to raise PredictionUnavailable returns 503 with exact copy."""
    predictor = app.extensions["predictor"]

    def _fail(_symptom_ids):
        raise PredictionUnavailable("simulated failure")

    monkeypatch.setattr(predictor, "predict_top3", _fail)

    resp = client.post("/check", data={"symptom": ["fever", "cough"]})
    assert resp.status_code == 503
    assert config.MSG_UNABLE_TO_PREDICT.encode() in resp.data
    assert b"simulated failure" not in resp.data
    assert b"Potential conditions" not in resp.data


def test_emergency_phrase_suppresses_scoring(client):
    """Safety: Emergency phrase returns 200 urgency state with disclaimer and no ranked conditions."""
    resp = client.post("/check", data={"symptoms_text": "chest pain, fever"})
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert config.URGENCY_TEXT in html
    assert config.DISCLAIMER_TEXT in html
    assert "Potential conditions" not in html
    assert "Save results" not in html


def test_payload_too_large_returns_413(client):
    """Security (G1): Request body > 8 KiB returns 413 and exact too-long message."""
    oversized = "a" * (config.MAX_CONTENT_LENGTH + 512)
    resp = client.post("/check", data={"symptoms_text": oversized})
    assert resp.status_code == 413
    assert config.MSG_TOO_LONG.encode() in resp.data


def test_unsupported_media_type_returns_415(client):
    """Security: JSON POST to /check returns 415 with form-submission message."""
    resp = client.post("/check", json={"symptoms": ["fever"]})
    assert resp.status_code == 415
    assert config.MSG_UNSUPPORTED_MEDIA.encode() in resp.data


def test_xss_input_is_escaped(client):
    """Security (G2): Markup-like symptom text is HTML-escaped and never reflected raw."""
    resp = client.post("/check", data={"symptoms_text": "<script>alert(1)</script>"})
    assert resp.status_code == 422
    assert b"<script>alert(1)</script>" not in resp.data
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in resp.data


def test_form_labels_intro_and_stylesheet(client):
    """UX: Form renders intro line, accessible labels, skip link, and static/styles.css."""
    resp = client.get("/checker")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "static/styles.css" in html
    assert "Skip to main content" in html
    assert "Select one or more symptoms below or type symptom names" in html
    assert "<legend>Select symptoms</legend>" in html
    assert "Additional symptoms (optional)" in html
    assert "Abdominal cramps" in html
    assert "Fever" in html


def test_results_page_has_how_to_read_heading_and_disclaimer(client):
    """UX: Results page includes 'How to read this result' heading and disclaimer text."""
    resp = client.post("/check", data={"symptom": ["fever", "cough"]})
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "How to read this result" in html
    assert config.DISCLAIMER_TEXT in html
    assert config.SCORE_EXPLANATION_TEXT in html
    assert "static/styles.css" in html


def test_emergency_and_error_pages_share_app_layout(client):
    """UX: Emergency, 413, and unable-to-predict pages share the base app layout."""
    urg = client.post("/check", data={"symptoms_text": "chest pain"}).get_data(as_text=True)
    assert "Emergency: call your local emergency number now" in urg
    assert "static/styles.css" in urg
    assert config.DISCLAIMER_TEXT in urg

    err_413 = client.post(
        "/check", data={"symptoms_text": "a" * (config.MAX_CONTENT_LENGTH + 256)}
    )
    assert err_413.status_code == 413
    html_413 = err_413.get_data(as_text=True)
    assert "HealthTrack AI" in html_413
    assert "static/styles.css" in html_413
    assert config.MSG_TOO_LONG in html_413

