"""Celery application for StuBase background jobs.

The worker is a separate process:  ``celery -A app.production.celery_app worker``.

The task imports the app factory so each task executes inside the Flask
application context (DB session, config, R2 client, etc.).
"""
import os

from celery import Celery

celery = Celery("stubase")

# Read broker/backend from the Flask Config (which loads .env).
from app.config import Config  # noqa: E402

celery.conf.update(
    broker_url=os.environ.get("CELERY_BROKER_URL") or Config.CELERY_BROKER_URL,
    result_backend=os.environ.get("CELERY_RESULT_BACKEND")
    or Config.CELERY_RESULT_BACKEND,
    task_default_queue=os.environ.get("CELERY_TASK_QUEUE")
    or Config.CELERY_TASK_DEFAULT_QUEUE,
    task_time_limit=int(os.environ.get("CELERY_TASK_TIME_LIMIT", "300")),
    # One worker picks up a task at a time; keep the DB session bounded.
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
