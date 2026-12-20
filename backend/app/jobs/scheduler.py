"""Runs the jobs on a timer inside the API process (see main.py).

Each job is a plain function taking a session and the current time, so tests
call them directly with a fake clock. This module only adds the timing."""

import logging
from collections.abc import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session, sessionmaker

from app.clock import utcnow
from app.db import SessionLocal
from app.jobs.auto_approve import auto_approve
from app.jobs.reminders import send_reminders
from app.jobs.retention import purge_expired_photos
from app.storage import Storage

logger = logging.getLogger(__name__)


def _run(name: str, job: Callable[[Session], object], factory: sessionmaker) -> None:
    """One run in its own session. A failure is logged and the next run starts fresh."""
    try:
        with factory() as session:
            result = job(session)
        logger.info("Job %s finished: %s", name, result)
    except Exception:
        logger.exception("Job %s failed", name)


def build_scheduler(
    storage: Storage, factory: sessionmaker = SessionLocal
) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(
        timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1}
    )
    every_five_minutes = {"trigger": "interval", "minutes": 5}
    scheduler.add_job(
        _run,
        id="reminders",
        args=["reminders", lambda s: send_reminders(s, utcnow()), factory],
        **every_five_minutes,
    )
    scheduler.add_job(
        _run,
        id="auto_approve",
        args=["auto_approve", lambda s: auto_approve(s, utcnow()), factory],
        **every_five_minutes,
    )
    scheduler.add_job(
        _run,
        id="retention",
        args=["retention", lambda s: purge_expired_photos(s, storage, utcnow()), factory],
        trigger="cron",
        hour=3,
        minute=0,
    )
    return scheduler
