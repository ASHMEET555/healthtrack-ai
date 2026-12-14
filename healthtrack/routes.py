"""HTTP routes for HealthTrack AI.

Dependency direction: routes -> input/safety -> model/ranking -> report.
All InputError, PredictionUnavailable, 413, 415, and 500 responses are
handled centrally by error handlers registered in create_app.
"""

from __future__ import annotations

from flask import Blueprint, abort, current_app, render_template, request

from healthtrack import config
from healthtrack.errors import PredictionUnavailable
from healthtrack.input import parse_symptoms
from healthtrack.report import build_report
from healthtrack.vocab import load_vocabulary

bp = Blueprint("main", __name__)


@bp.get("/")
def landing():
    """Render the interactive HealthTrack AI landing page."""
    return render_template(
        "landing.html",
        disclaimer=config.DISCLAIMER_TEXT,
        urgency_text=config.URGENCY_TEXT,
    )


@bp.get("/checker")
def checker():
    """Render the symptom input form."""
    vocab = load_vocabulary()
    return render_template(
        "form.html",
        symptoms=vocab.form_choices,
        selected_ids=set(),
        symptoms_text="",
        error_message=None,
        disclaimer=config.DISCLAIMER_TEXT,
        urgency_text=config.URGENCY_TEXT,
    )


@bp.post("/check")
def check():
    """Parse submitted symptoms, handle urgency, run model, and render results."""
    if request.content_type and request.mimetype != "application/x-www-form-urlencoded":
        abort(415)

    vocab = load_vocabulary()
    parsed = parse_symptoms(
        selected_values=request.form.getlist("symptom"),
        raw_text=request.form.get("symptoms_text", ""),
        vocab=vocab,
    )

    if parsed.is_urgent:
        return render_template(
            "urgency.html",
            disclaimer=config.DISCLAIMER_TEXT,
            urgency_text=config.URGENCY_TEXT,
        )

    predictor = current_app.extensions.get("predictor")
    if predictor is None:
        raise PredictionUnavailable()

    predictions = predictor.predict_top3(parsed.symptom_ids)
    report = build_report(
        recognized_labels=parsed.recognized_labels,
        predictions=predictions,
        model_kind=predictor.artifact.model_kind,
        dataset_sha256=predictor.artifact.dataset_sha256,
        unrecognized_count=parsed.unrecognized_count,
    )

    return render_template(
        "results.html",
        report=report,
        score_explanation=config.SCORE_EXPLANATION_TEXT,
        disclaimer=config.DISCLAIMER_TEXT,
        urgency_text=config.URGENCY_TEXT,
    )
