"""HTTP route tests for Phase 1 symptom form and empty validation."""

import pytest


def test_get_form_returns_200(client):
    """GET / renders the symptom form with safety and disclaimer copy."""
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Check your symptoms" in resp.data
    assert b"Check symptoms" in resp.data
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
    """Submitting empty, whitespace, or delimiter-only input returns 422 and exact message."""
    resp = client.post("/check", data=payload)
    assert resp.status_code == 422
    assert b"Please enter at least one symptom" in resp.data
    assert resp.headers.get("Cache-Control") == "no-store"


def test_nonempty_form_phase1_returns_503(client):
    """Non-empty submission before model wiring returns 503 and exact unavailable message."""
    resp = client.post("/check", data={"symptom": ["fever"]})
    assert resp.status_code == 503
    assert b"Unable to predict conditions at this time" in resp.data

