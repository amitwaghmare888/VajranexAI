"""Vercel ASGI entrypoint exporting the FastAPI `app` instance."""

from app.main import create_app

app = create_app()
