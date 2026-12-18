"""StuBase production-readiness toolkit.

Every concern in this package degrades gracefully when its backing service
is unavailable:

* ``logging_setup``   - always on (text or JSON, env-selectable).
* ``sentry_integration`` - only when ``SENTRY_DSN`` is set.
* ``rate_limit``      - only when ``RATELIMIT_ENABLED`` (default true).
* ``request_context`` - only when ``REQUEST_ID_ENABLED`` (default true).
* ``metrics``         - only when ``METRICS_ENABLED`` (default true).
* ``caching``        - always functional (in-memory default; Redis opt-in).
* ``readiness``      - extends ``/ready`` to check Redis when configured.
* ``celery_app`` / ``tasks`` - worker-only; no hard runtime dependency.

Call ``initialize(app)`` from the application factory after the Flask app is
created and the DB/other extensions are initialised.
"""
import logging

from . import (
    caching,
    celery_app,
    logging_setup,
    metrics,
    rate_limit,
    readiness,
    request_context,
    sentry_integration,
)

__all__ = [
    "initialize",
    "caching",
    "celery_app",
    "logging_setup",
    "metrics",
    "rate_limit",
    "readiness",
    "request_context",
    "sentry_integration",
]

logger = logging.getLogger("stubase.production")


def initialize(app):
    """Wire all production modules into the given Flask app.

    Must be called after ``create_app`` has registered the blueprints and
    before the app is served. The order below matters: logging first (so the
    other modules' init messages are captured), then Sentry (so early errors
    are captured), then the per-request hooks, then caching.
    """
    logging_setup.configure_logging(app)

    # rate_limit.init must run before the route modules apply the
    # login_limit / export_limit decorators. It is safe to call here even
    # though the app factory calls it again later; the function is
    # idempotent (returns the existing limiter).
    rate_limit.init(app)

    sentry_integration.register(app)
    request_context.register(app)
    metrics.register(app)
    caching.cache.init_app(app)
    readiness.register(app)

    logger.info("Production modules initialised for %s", app.name)
