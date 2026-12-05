
"""
BillFlow Background Scheduler Tests.

Tests scheduler configuration, startup,
shutdown, execution, status and event handling.
"""

import unittest

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from apscheduler.events import (
    EVENT_JOB_EXECUTED,
    EVENT_JOB_ERROR,
    EVENT_JOB_MISSED,
    EVENT_JOB_MAX_INSTANCES
)

from app.services import scheduler_service


class TestSchedulerService(unittest.TestCase):

    def setUp(self):

        self.module = (
            "app.services.scheduler_service"
        )

        self.settings_patcher = patch(
            f"{self.module}.settings"
        )

        self.scheduler_patcher = patch(
            f"{self.module}.BackgroundScheduler"
        )

        self.billing_patcher = patch(
            f"{self.module}.run_automatic_billing"
        )

        self.state_patcher = patch(
            f"{self.module}._scheduler",
            None
        )

        self.mock_settings = (
            self.settings_patcher.start()
        )

        self.mock_scheduler_class = (
            self.scheduler_patcher.start()
        )

        self.mock_billing = (
            self.billing_patcher.start()
        )

        self.state_patcher.start()

        self.addCleanup(
            self.settings_patcher.stop
        )

        self.addCleanup(
            self.scheduler_patcher.stop
        )

        self.addCleanup(
            self.billing_patcher.stop
        )

        self.addCleanup(
            self.state_patcher.stop
        )

        self.mock_settings.BILLING_SCHEDULER_ENABLED = False

        self.mock_settings.BILLING_SCHEDULER_INTERVAL_MINUTES = 60

        self.mock_settings.BILLING_SCHEDULER_TIMEZONE = "UTC"

        self.mock_settings.BILLING_DEFAULT_TAX_RATE = (
            Decimal("18.00")
        )

        self.mock_scheduler = (
            self.mock_scheduler_class.return_value
        )

        self.mock_scheduler.running = False

        self.mock_billing.return_value = {
            "generated": 0,
            "skipped": 2,
            "failed": 0
        }


    # ==========================================
    # DISABLED SCHEDULER TESTS
    # ==========================================

    def test_scheduler_disabled(self):

        result = scheduler_service.start_scheduler()

        self.assertFalse(result)

        self.mock_scheduler_class.assert_not_called()


    def test_disabled_billing_job(self):

        result = scheduler_service.execute_billing_job()

        self.assertEqual(
            result,
            {"status": "disabled"}
        )

        self.mock_billing.assert_not_called()


    def test_disabled_scheduler_status(self):

        result = scheduler_service.get_scheduler_status()

        self.assertFalse(result["enabled"])

        self.assertFalse(result["running"])

        self.assertIsNone(result["next_run_time"])


    # ==========================================
    # SCHEDULER STARTUP TESTS
    # ==========================================

    def test_scheduler_startup(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        result = scheduler_service.start_scheduler()

        self.assertTrue(result)

        self.mock_scheduler.start.assert_called_once()


    def test_scheduler_timezone(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.assertEqual(
            self.mock_scheduler_class.call_args.kwargs[
                "timezone"
            ],
            "UTC"
        )


    def test_billing_job_registered(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.add_job.assert_called_once()

        arguments = (
            self.mock_scheduler.add_job.call_args.kwargs
        )

        self.assertEqual(
            arguments["id"],
            scheduler_service.BILLING_JOB_ID
        )

        self.assertEqual(
            arguments["func"],
            scheduler_service.execute_billing_job
        )


    def test_scheduler_interval(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        trigger = (
            self.mock_scheduler.add_job
            .call_args.kwargs["trigger"]
        )

        self.assertEqual(
            trigger.interval.total_seconds(),
            3600
        )


    def test_single_job_instance(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        arguments = (
            self.mock_scheduler.add_job.call_args.kwargs
        )

        self.assertEqual(
            arguments["max_instances"], 1
        )


    def test_job_coalescing(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        arguments = (
            self.mock_scheduler.add_job.call_args.kwargs
        )

        self.assertTrue(arguments["coalesce"])


    def test_misfire_grace_time(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        arguments = (
            self.mock_scheduler.add_job.call_args.kwargs
        )

        self.assertEqual(
            arguments["misfire_grace_time"],
            300
        )


    def test_event_listener_registered(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.add_listener.assert_called_once()

        arguments = (
            self.mock_scheduler.add_listener.call_args.args
        )

        self.assertEqual(
            arguments[0],
            scheduler_service.scheduler_event_listener
        )

        self.assertEqual(
            arguments[1],
            EVENT_JOB_EXECUTED
            | EVENT_JOB_ERROR
            | EVENT_JOB_MISSED
            | EVENT_JOB_MAX_INSTANCES
        )


    def test_duplicate_scheduler_start_prevented(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.running = True

        result = scheduler_service.start_scheduler()

        self.assertTrue(result)

        self.mock_scheduler.start.assert_called_once()

        self.mock_scheduler_class.assert_called_once()


    def test_scheduler_startup_failure(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        self.mock_scheduler.start.side_effect = (
            RuntimeError("Scheduler startup failed")
        )

        with self.assertLogs(
            self.module,
            level="ERROR"
        ):

            with self.assertRaises(RuntimeError):

                scheduler_service.start_scheduler()

        self.assertIsNone(
            scheduler_service._scheduler
        )


    # ==========================================
    # AUTOMATIC BILLING EXECUTION
    # ==========================================

    def test_enabled_billing_job(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        result = scheduler_service.execute_billing_job()

        self.mock_billing.assert_called_once_with(
            dry_run=False
        )

        self.assertEqual(result["generated"], 0)

        self.assertEqual(result["skipped"], 2)

        self.assertEqual(result["failed"], 0)


    def test_billing_job_failure(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        self.mock_billing.side_effect = (
            RuntimeError("Billing execution failed")
        )

        with self.assertRaises(RuntimeError):

            scheduler_service.execute_billing_job()


    # ==========================================
    # SCHEDULER SHUTDOWN TESTS
    # ==========================================

    def test_stop_inactive_scheduler(self):

        scheduler_service.stop_scheduler()

        self.mock_scheduler.shutdown.assert_not_called()


    def test_graceful_scheduler_shutdown(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.running = True

        scheduler_service.stop_scheduler()

        self.mock_scheduler.shutdown.assert_called_once_with(
            wait=True
        )

        self.assertIsNone(
            scheduler_service._scheduler
        )


    def test_repeated_scheduler_shutdown(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.running = True

        scheduler_service.stop_scheduler()

        scheduler_service.stop_scheduler()

        self.mock_scheduler.shutdown.assert_called_once()


    # ==========================================
    # SCHEDULER STATUS TESTS
    # ==========================================

    def test_running_scheduler_status(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.running = True

        self.mock_scheduler.get_job.return_value = None

        result = scheduler_service.get_scheduler_status()

        self.assertTrue(result["enabled"])

        self.assertTrue(result["running"])

        self.assertEqual(
            result["interval_minutes"], 60
        )


    def test_next_execution_time(self):

        self.mock_settings.BILLING_SCHEDULER_ENABLED = True

        scheduler_service.start_scheduler()

        self.mock_scheduler.running = True

        next_run = datetime(
            2027, 1, 5, 10, 0,
            tzinfo=timezone.utc
        )

        self.mock_scheduler.get_job.return_value = (
            SimpleNamespace(
                next_run_time=next_run
            )
        )

        result = scheduler_service.get_scheduler_status()

        self.assertEqual(
            result["next_run_time"],
            next_run.isoformat()
        )


    def test_scheduler_default_tax_rate(self):

        result = scheduler_service.get_scheduler_status()

        self.assertEqual(
            result["default_tax_rate"],
            "18.00"
        )


    # ==========================================
    # SCHEDULER EVENT LOGGING
    # ==========================================

    def test_successful_job_event(self):

        event = SimpleNamespace(
            code=EVENT_JOB_EXECUTED,
            job_id="test_job"
        )

        with self.assertLogs(
            self.module,
            level="INFO"
        ) as logs:

            scheduler_service.scheduler_event_listener(
                event
            )

        self.assertIn(
            "executed successfully",
            logs.output[0]
        )


    def test_failed_job_event(self):

        event = SimpleNamespace(
            code=EVENT_JOB_ERROR,
            job_id="test_job",
            exception=RuntimeError("Test error")
        )

        with self.assertLogs(
            self.module,
            level="ERROR"
        ) as logs:

            scheduler_service.scheduler_event_listener(
                event
            )

        self.assertIn(
            "failed",
            logs.output[0]
        )


    def test_missed_job_event(self):

        event = SimpleNamespace(
            code=EVENT_JOB_MISSED,
            job_id="test_job"
        )

        with self.assertLogs(
            self.module,
            level="WARNING"
        ) as logs:

            scheduler_service.scheduler_event_listener(
                event
            )

        self.assertIn(
            "missed its execution",
            logs.output[0]
        )


    def test_maximum_instances_event(self):

        event = SimpleNamespace(
            code=EVENT_JOB_MAX_INSTANCES,
            job_id="test_job"
        )

        with self.assertLogs(
            self.module,
            level="WARNING"
        ) as logs:

            scheduler_service.scheduler_event_listener(
                event
            )

        self.assertIn(
            "already running",
            logs.output[0]
        )


if __name__ == "__main__":

    unittest.main()
