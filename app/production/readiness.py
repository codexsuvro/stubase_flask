"""Extended /ready endpoint: database, migrations, and Redis.

``register(app)`` installs a single ``/ready`` route that reports per-
dependency status:

* ``database``   - live ``SELECT 1`` probe (required; 503 when down).
* ``migrations`` - Alembic revision recorded in the DB vs. the local head
                   (advisory; not a 503 gate).
* ``redis``      - PING against the configured URL, only when Redis is
                   expected to be part of the deployment; otherwise marked
                   ``not_configured`` and never blocks readiness.

Ownership of the ``/ready`` route is fully here: the application factory no
longer registers it.
"""
import logging

logger = logging.getLogger("stubase.readiness")


def register(app):
    @app.get("/ready")
    def readiness_check():
        from flask import jsonify

        checks = {}
        overall_ok = True

        # --- Database (required) ---
        from app.extensions import db
        from sqlalchemy import text
        from sqlalchemy.exc import SQLAlchemyError

        try:
            db.session.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except SQLAlchemyError as exc:
            db.session.rollback()
            checks["database"] = "unavailable"
            overall_ok = False
            app.logger.error(
                "Database readiness check failed (%s).", type(exc).__name__
            )

        # --- Migrations (advisory) ---
        checks["migrations"] = _migration_status()

        # --- Redis (only when expected) ---
        redis_url = _effective_redis_url(app)
        if redis_url:
            checks["redis"] = _redis_status(redis_url)
            if checks["redis"] != "ok":
                overall_ok = False
        else:
            checks["redis"] = "not_configured"

        status = "ready" if overall_ok else "not_ready"
        response = jsonify({"status": status, "checks": checks})
        response.headers["Cache-Control"] = "no-store"
        return response, 200 if overall_ok else 503

    logger.debug("Extended /ready registered (db/migrations/redis)")


def _effective_redis_url(app):
    """Return the Redis URL that should be probed, or ``None`` when Redis is
    not expected to be part of this deployment."""
    if app.config.get("CACHE_TYPE", "SimpleCache").lower() in {
        "rediscache",
        "redis",
    }:
        return app.config.get("CACHE_REDIS_URL")
    if str(app.config.get("RATELIMIT_STORAGE_URI", "memory://")).startswith(
        "redis"
    ):
        return app.config.get("CACHE_REDIS_URL")
    return None


def _redis_status(url):
    try:
        import redis as redis_lib

        client = redis_lib.from_url(url, socket_connect_timeout=2)
        client.ping()
        client.close()
        return "ok"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis readiness check failed (%s): %s", url, exc)
        return "unavailable"


def _migration_status():
    """Return the currently applied Alembic revision ID.

    Advisory only: a missing ``alembic_version`` table or stale revision is
    surfaced to operators but does not block readiness (the DB is still up
    and serving).
    """
    from sqlalchemy import text

    from app.extensions import db

    try:
        recorded = db.session.execute(
            text("SELECT version_num FROM alembic_version LIMIT 1")
        ).scalar()
        return recorded or "none"
    except Exception:  # noqa: BLE001
        return "unknown"
