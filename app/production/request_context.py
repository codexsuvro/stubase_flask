"""Per-request context: request-ID propagation and request-line logging.

Generates or accepts an inbound ``X-Request-ID`` header, stores it on
``flask.g`` for the duration of the request, echoes it back on the response,
and emits a structured request-completion log line (method, path, status,
latency, request_id, remote).
"""
import logging
import time
import uuid

from flask import g, request

logger = logging.getLogger("stubase.request")


def _new_request_id():
    return uuid.uuid4().hex


def register(app):
    enabled = app.config.get("REQUEST_ID_ENABLED", True)
    if not enabled:
        return

    @app.before_request
    def _set_request_id():
        incoming = request.headers.get("X-Request-ID")
        g.request_id = incoming or _new_request_id()
        g.request_started = time.perf_counter()

    @app.after_request
    def _finish_request(response):
        # Only log completed requests; error-path (5xx) is also logged via
        # the same after_request hook because after_request runs for all
        # responses including error handlers.
        started = getattr(g, "request_started", None)
        duration_ms = (time.perf_counter() - started) * 1000.0 if started else 0.0
        response.headers["X-Request-ID"] = getattr(g, "request_id", "")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        logger.info(
            "request",
            extra={
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": round(duration_ms, 2),
                "request_id": getattr(g, "request_id", ""),
                "remote": request.remote_addr or "",
            },
        )
        return response
