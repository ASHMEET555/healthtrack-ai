"""HTTP routes for HealthTrack AI."""

import re

from flask import Blueprint, render_template, request

from healthtrack import config

bp = Blueprint("main", __name__)

# Phase 1 minimal symptom list; replaced by vocab.py in Phase 4
_PHASE1_SYMPTOMS = [
    ("abdominal_cramps", "Abdominal cramps"),
    ("body_aches", "Body aches"),
    ("congestion", "Congestion"),
    ("cough", "Cough"),
    ("diarrhea", "Diarrhea"),
    ("dizziness", "Dizziness"),
    ("fatigue", "Fatigue"),
    ("fever", "Fever"),
    ("head_pressure", "Head pressure"),
    ("headache", "Headache"),
    ("itchy_eyes", "Itchy eyes"),
    ("light_sensitivity", "Light sensitivity"),
    ("nausea", "Nausea"),
    ("neck_tension", "Neck tension"),
    ("runny_nose", "Runny nose"),
    ("sneezing", "Sneezing"),
    ("sore_throat", "Sore throat"),
    ("sound_sensitivity", "Sound sensitivity"),
    ("vomiting", "Vomiting"),
]

_DELIMITER_RE = re.compile(r"[,;\s]+")


def _render_form(
    error_message: str | None = None,
    selected_ids: list[str] | None = None,
    symptoms_text: str = "",
    status_code: int = 200,
):
    return (
        render_template(
            "form.html",
            symptoms=_PHASE1_SYMPTOMS,
            selected_ids=set(selected_ids or []),
            symptoms_text=symptoms_text,
            error_message=error_message,
            disclaimer=config.DISCLAIMER_TEXT,
            urgency_text=config.URGENCY_TEXT,
        ),
        status_code,
    )


@bp.get("/")
def index():
    """Render the symptom input form."""
    return _render_form()


@bp.post("/check")
def check():
    """Validate submitted symptoms and return predictions or an error."""
    selected_ids = [s.strip() for s in request.form.getlist("symptom") if s.strip()]
    raw_text = request.form.get("symptoms_text", "")
    text_tokens = [tok for tok in _DELIMITER_RE.split(raw_text) if tok]

    if not selected_ids and not text_tokens:
        return _render_form(
            error_message=config.MSG_EMPTY_SYMPTOMS,
            selected_ids=selected_ids,
            symptoms_text=raw_text,
            status_code=422,
        )

    return _render_form(
        error_message=config.MSG_UNABLE_TO_PREDICT,
        selected_ids=selected_ids,
        symptoms_text=raw_text,
        status_code=503,
    )
