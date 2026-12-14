"""Vercel serverless entrypoint for HealthTrack AI."""

from healthtrack import create_app

app = create_app()
