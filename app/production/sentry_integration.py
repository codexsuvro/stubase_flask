"""Sentry error tracking, enabled only when ``SENTRY_DSN`` is set.

Attaches the current request-id to events for correlation with app logs.
No-op when the DSN is absent (development without error tracking).
"""
import logging

logger = logging.getLogger("stubase.sentry")


def register(app):
    dsn = app.config.get("SENTRY_DSN")
    if not dsn:
        return

    import flask
    import sentry_sdk
    from sentry_sdk.integrations.flask import FlaskIntegration
    from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

    sentry_sdk.init(
        dsn=dsn,
        integrations=[FlaskIntegration(), SqlalchemyIntegration()],
        environment=app.config.get("SENTRY_ENVIRONMENT", "development"),
        traces_sample_rate=app.config.get("SENTRY_TRACES_SAMPLE_RATE", 0.0),
        send_default_pii=False,
    )

    @app.after_request
    def _attach_request_id(response):
        rid = getattr(flask.g, "request_id", "")
        if rid:
            sentry_sdk.set_context("request", {"request_id": rid})
        return response

    logger.info(
        "Sentry initialized (env=%s)",
        app.config.get("SENTRY_ENVIRONMENT", "development"),
    )
