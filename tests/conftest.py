"""Shared pytest fixtures for HealthTrack AI."""

import pytest

from healthtrack import create_app


@pytest.fixture()
def app():
    """Create a Flask application configured for testing."""
    application = create_app({"TESTING": True})
    return application


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()
