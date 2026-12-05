
"""
BillFlow Background Scheduler.

Manages automatic invoice generation using
APScheduler with configurable execution intervals,
logging and graceful application shutdown.
"""

import logging

from threading import RLock
from datetime import datetime, timezone

from apscheduler.schedulers.background import (
    BackgroundScheduler
)

from apscheduler.triggers.interval import (
    IntervalTrigger
)

from apscheduler.events import (
    EVENT_JOB_EXECUTED,
    EVENT_JOB_ERROR,
    EVENT_JOB_MISSED,
    EVENT_JOB_MAX_INSTANCES
)

from app.config import settings

from app.services.automatic_billing_service import (
    run_automatic_billing
)


logger = logging.getLogger(__name__)


BILLING_JOB_ID = "billflow_automatic_billing"

_scheduler: BackgroundScheduler | None = None

_scheduler_lock = RLock()


# ==========================================
# AUTOMATIC BILLING JOB
# ==========================================

def execute_billing_job() -> dict:

    if not settings.BILLING_SCHEDULER_ENABLED:

        logger.info(
            "Automatic billing is disabled."
        )

        return {
            "status": "disabled"
        }

    logger.info(
        "Scheduled billing job started at %s",
        datetime.now(timezone.utc).isoformat()
    )

    summary = run_automatic_billing(
        dry_run=False
    )

    logger.info(
        "Scheduled billing completed: "
        "generated=%s, skipped=%s, failed=%s",
        summary["generated"],
        summary["skipped"],
        summary["failed"]
    )

    return summary


# ==========================================
# SCHEDULER EVENT MONITORING
# ==========================================

def scheduler_event_listener(event):

    if event.code == EVENT_JOB_ERROR:

        logger.error(
            "Scheduled job %s failed: %s",
            event.job_id,
            event.exception
        )

    elif event.code == EVENT_JOB_MISSED:

        logger.warning(
            "Scheduled job %s missed its execution.",
            event.job_id
        )

    elif event.code == EVENT_JOB_MAX_INSTANCES:

        logger.warning(
            "Scheduled job %s skipped because "
            "another execution is already running.",
            event.job_id
        )

    elif event.code == EVENT_JOB_EXECUTED:

        logger.info(
            "Scheduled job %s executed successfully.",
            event.job_id
        )


# ==========================================
# START SCHEDULER
# ==========================================

def start_scheduler() -> bool:

    global _scheduler

    with _scheduler_lock:

        if not settings.BILLING_SCHEDULER_ENABLED:

            logger.info(
                "BillFlow billing scheduler is disabled."
            )

            return False

        if _scheduler is not None:

            if _scheduler.running:

                logger.info(
                    "Billing scheduler is already running."
                )

                return True

        scheduler = BackgroundScheduler(
            timezone=settings.BILLING_SCHEDULER_TIMEZONE,

            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300
            }
        )

        scheduler.add_listener(
            scheduler_event_listener,

            EVENT_JOB_EXECUTED
            | EVENT_JOB_ERROR
            | EVENT_JOB_MISSED
            | EVENT_JOB_MAX_INSTANCES
        )

        scheduler.add_job(

            func=execute_billing_job,

            trigger=IntervalTrigger(
                minutes=(
                    settings
                    .BILLING_SCHEDULER_INTERVAL_MINUTES
                ),

                timezone=(
                    settings
                    .BILLING_SCHEDULER_TIMEZONE
                )
            ),

            id=BILLING_JOB_ID,

            name="BillFlow Automatic Invoice Generation",

            replace_existing=True,

            max_instances=1,

            coalesce=True,

            misfire_grace_time=300
        )

        try:

            scheduler.start()

        except Exception:

            logger.exception(
                "Failed to start billing scheduler."
            )

            if scheduler.running:
                scheduler.shutdown(wait=False)

            raise

        _scheduler = scheduler

        logger.info(
            "BillFlow billing scheduler started. "
            "Interval: %s minutes.",
            settings.BILLING_SCHEDULER_INTERVAL_MINUTES
        )

        return True


# ==========================================
# STOP SCHEDULER
# ==========================================

def stop_scheduler() -> None:

    global _scheduler

    with _scheduler_lock:

        if _scheduler is None:

            return

        try:

            if _scheduler.running:

                _scheduler.shutdown(
                    wait=True
                )

                logger.info(
                    "BillFlow billing scheduler stopped."
                )

        finally:

            _scheduler = None


# ==========================================
# SCHEDULER STATUS
# ==========================================

def get_scheduler_status() -> dict:

    with _scheduler_lock:

        running = (
            _scheduler is not None
            and _scheduler.running
        )

        next_run = None

        if running:

            job = _scheduler.get_job(
                BILLING_JOB_ID
            )

            if job is not None:

                if job.next_run_time is not None:

                    next_run = (
                        job.next_run_time.isoformat()
                    )

        return {
            "enabled": (
                settings.BILLING_SCHEDULER_ENABLED
            ),

            "running": running,

            "job_id": BILLING_JOB_ID,

            "interval_minutes": (
                settings
                .BILLING_SCHEDULER_INTERVAL_MINUTES
            ),

            "timezone": (
                settings.BILLING_SCHEDULER_TIMEZONE
            ),

            "default_tax_rate": str(
                settings.BILLING_DEFAULT_TAX_RATE
            ),

            "next_run_time": next_run
        }
