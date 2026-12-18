"""WSGI entry point for the production/deployment server.

Gunicorn (and any WSGI server) loads this:  ``gunicorn wsgi:app``.

Kept separate from ``run.py`` so the debug dev-server stays optional.
"""
from app import create_app

app = create_app()
