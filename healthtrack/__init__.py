"""HealthTrack AI Flask application factory."""

import logging

from flask import Flask, render_template

from healthtrack import config
from healthtrack.errors import InputError, PredictionUnavailable
from healthtrack.model import load_predictor
from healthtrack.vocab import load_vocabulary

logger = logging.getLogger(__name__)


_ERROR_HINTS: dict[str, str] = {
    "EMPTY_INPUT": "Select at least one checkbox or type a supported symptom name below.",
    "UNMAPPED": "Choose from the listed symptoms or check the spelling of typed symptom names.",
    "TOO_LONG": "Keep your input under 500 characters and at most 32 symptom items.",
    "PAYLOAD_TOO_LARGE": "Your submission exceeded the 8 KiB request limit. Keep your input under 500 characters and 32 items.",
    "UNSUPPORTED_MEDIA": "Use the web form below to submit your symptoms.",
    "PREDICTION_UNAVAILABLE": "The prediction service is currently unavailable. Please try again later.",
    "INTERNAL_ERROR": "An unexpected error occurred. Please try again later.",
}


def _render_error_form(
    message: str,
    status_code: int,
    error_hint: str | None = None,
    selected_ids: list[str] | None = None,
    symptoms_text: str = "",
):
    """Render the symptom form with an inline error summary."""
    vocab = load_vocabulary()
    return (
        render_template(
            "form.html",
            symptoms=vocab.form_choices,
            selected_ids=set(selected_ids or []),
            symptoms_text=symptoms_text,
            error_message=message,
            error_hint=error_hint,
            disclaimer=config.DISCLAIMER_TEXT,
            urgency_text=config.URGENCY_TEXT,
        ),
        status_code,
    )


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the HealthTrack Flask application."""
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=config.MAX_CONTENT_LENGTH,
        MAX_FORM_MEMORY_SIZE=config.MAX_FORM_MEMORY_SIZE,
        MAX_FORM_PARTS=config.MAX_FORM_PARTS,
        ARTIFACT_PATH=config.DEFAULT_ARTIFACT_PATH,
    )
    if test_config:
        app.config.update(test_config)

    # Load and validate the read-only predictor once at startup.
    # If missing or invalid, keep the app running so GET / works and POST /check returns 503.
    try:
        app.extensions["predictor"] = load_predictor(app.config["ARTIFACT_PATH"])
    except PredictionUnavailable as exc:
        logger.warning("Model unavailable at startup: %s", exc.message)
        app.extensions["predictor"] = None

    from healthtrack.routes import bp

    app.register_blueprint(bp)

    @app.errorhandler(InputError)
    def _handle_input_error(exc: InputError):
        return _render_error_form(
            message=exc.message,
            status_code=exc.status_code,
            error_hint=_ERROR_HINTS.get(exc.code),
            selected_ids=exc.selected_ids,
            symptoms_text=exc.symptoms_text,
        )

    @app.errorhandler(PredictionUnavailable)
    def _handle_prediction_unavailable(exc: PredictionUnavailable):
        status, msg = config.ERROR_TABLE["PREDICTION_UNAVAILABLE"]
        return _render_error_form(
            message=msg,
            status_code=status,
            error_hint=_ERROR_HINTS["PREDICTION_UNAVAILABLE"],
        )

    @app.errorhandler(413)
    def _handle_payload_too_large(_exc):
        status, msg = config.ERROR_TABLE["PAYLOAD_TOO_LARGE"]
        return _render_error_form(
            message=msg,
            status_code=status,
            error_hint=_ERROR_HINTS["PAYLOAD_TOO_LARGE"],
        )

    @app.errorhandler(415)
    def _handle_unsupported_media(_exc):
        status, msg = config.ERROR_TABLE["UNSUPPORTED_MEDIA"]
        return _render_error_form(
            message=msg,
            status_code=status,
            error_hint=_ERROR_HINTS["UNSUPPORTED_MEDIA"],
        )

    @app.errorhandler(500)
    def _handle_internal_error(_exc):
        status, msg = config.ERROR_TABLE["INTERNAL_ERROR"]
        return _render_error_form(
            message=msg,
            status_code=status,
            error_hint=_ERROR_HINTS["INTERNAL_ERROR"],
        )

    @app.after_request
    def _set_no_store(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    return app
