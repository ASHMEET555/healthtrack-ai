"""HealthTrack AI Flask application factory."""

from flask import Flask

from healthtrack import config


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

    from healthtrack.routes import bp

    app.register_blueprint(bp)

    @app.after_request
    def _set_no_store(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    return app
