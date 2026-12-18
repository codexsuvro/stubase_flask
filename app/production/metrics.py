"""Prometheus metrics exposed at ``/metrics``.

Registers a request latency/count histogram and a per-endpoint counter,
and wires a before/after-request hook to observe them. Guarded by
``METRICS_ENABLED`` so the endpoint is a no-op (404) when disabled.
"""
import time

from flask import g, request
from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
)

REQUESTS_TOTAL = Counter(
    "stubase_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_DURATION = Histogram(
    "stubase_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)


def register(app):
    if not app.config.get("METRICS_ENABLED", True):
        return

    @app.before_request
    def _start_timer():
        g._metrics_started = time.perf_counter()

    @app.after_request
    def _observe(response):
        started = getattr(g, "_metrics_started", None)
        if started is None:
            return response
        endpoint = request.endpoint or "unrouted"
        REQUESTS_TOTAL.labels(
            method=request.method,
            endpoint=endpoint,
            status=str(response.status_code),
        ).inc()
        REQUEST_DURATION.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(time.perf_counter() - started)
        return response

    @app.get("/metrics")
    def metrics():
        return generate_latest(), 200, {
            "Content-Type": "text/plain; version=0.0.4; charset=utf-8",
        }
