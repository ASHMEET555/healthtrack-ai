"""Shared pytest fixtures for HealthTrack AI."""

import pytest

from healthtrack import create_app
from healthtrack.model import load_predictor
from scripts.train import train_and_export


@pytest.fixture(scope="session")
def trained_artifacts(tmp_path_factory):
    """Fit the real classifier once per test session into temporary artifacts."""
    out_dir = tmp_path_factory.mktemp("artifacts")
    model_path = out_dir / "model.json"
    metrics_path = out_dir / "metrics.json"
    metrics = train_and_export(
        model_output_path=model_path,
        metrics_output_path=metrics_path,
    )
    return {
        "model_path": model_path,
        "metrics_path": metrics_path,
        "metrics": metrics,
    }


@pytest.fixture(scope="session")
def predictor(trained_artifacts):
    """Return a validated Predictor loaded from the session-trained artifact."""
    return load_predictor(trained_artifacts["model_path"])


@pytest.fixture()
def app(trained_artifacts):
    """Create a Flask application configured for testing."""
    application = create_app(
        {
            "TESTING": True,
            "ARTIFACT_PATH": trained_artifacts["model_path"],
        }
    )
    return application


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()
