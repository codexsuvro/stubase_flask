"""Celery background tasks for StuBase.

Each task runs inside the Flask application context so it has access to the
database session, ``Config``, and R2 client. In development (no broker)
``dispatch_email_deliveries_sync`` can be called directly from the CLI or a
cron; in production the same work runs as a Celery task on the worker.
"""
import logging

from flask import current_app

from app.extensions import db
from app.notifications.delivery import (
    NotificationEmailConfigurationError,
    dispatch_pending_email_deliveries,
)

logger = logging.getLogger("stubase.tasks")

# Lazy-import so the module loads without a running Celery worker.
_celery = None


def _celery_app():
    global _celery
    if _celery is None:
        from app.production.celery_app import celery as c

        _celery = c
    return _celery


@_celery_app().task(name="stubase.dispatch_notification_emails", bind=True)
def dispatch_notification_emails_task(self, limit: int = 50):
    """Process up to ``limit`` queued notification email deliveries.

    Binds the task so the worker's ``self`` is available; runs the
    dispatch in the Flask application context.
    """
    app = current_app._get_current_object()  # noqa: SLF001
    with app.app_context():
        try:
            counts = dispatch_pending_email_deliveries(limit=limit)
        except NotificationEmailConfigurationError as exc:
            logger.error("Notification email config error: %s", exc)
            db.session.rollback()
            raise
        logger.info(
            "dispatch_notification_emails complete: "
            "sent=%d retrying=%d failed=%d",
            counts["sent"],
            counts["retrying"],
            counts["failed"],
        )
        return counts


def dispatch_email_deliveries_sync(limit: int = 50):
    """Run the email-dispatch work synchronously (dev / CLI / cron)."""
    return dispatch_pending_email_deliveries(limit=limit)


def dispatch_email_deliveries_async(limit: int = 50):
    """Enqueue the email-dispatch work on the Celery broker.

    Gracefully degrades: if the broker is not reachable (e.g. dev without
    Redis), the work is executed in-process instead of being dropped.
    Returns the Celery ``AsyncResult`` on success, or the counts dict on
    in-process fallback.
    """
    try:
        celery_app = _celery_app()
        result = celery_app.send_task(
            "stubase.dispatch_notification_emails",
            kwargs={"limit": limit},
        )
        logger.info("Queued email dispatch task %s (limit=%d)", result.id, limit)
        return result
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Celery broker unavailable (%s); dispatching in-process",
            type(exc).__name__,
        )
        return dispatch_email_deliveries_sync(limit=limit)
