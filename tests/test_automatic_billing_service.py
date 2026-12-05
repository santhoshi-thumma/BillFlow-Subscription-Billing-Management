
"""
BillFlow Automatic Billing Service Tests.

Tests subscription eligibility, duplicate prevention,
dry-run safety, invoice processing and error isolation.
"""

import unittest

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.services.automatic_billing_service import (
    get_active_subscription_ids,
    requires_invoice,
    run_automatic_billing
)


# ==========================================
# BILLING ELIGIBILITY TESTS
# ==========================================

class TestBillingEligibility(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        self.today = datetime.now(
            timezone.utc
        ).date()

        self.subscription = SimpleNamespace(
            id=6,
            status="active",
            start_date=self.today,
            trial_end_date=None
        )

        self.cycle = SimpleNamespace(
            id=1,
            subscription_id=6,
            cycle_start_date=self.today,
            renewal_date=(
                self.today + timedelta(days=30)
            )
        )

        self.db.get.return_value = (
            self.subscription
        )


    def test_get_active_subscription_ids(self):

        self.db.scalars.return_value.all.return_value = [
            6, 7
        ]

        result = get_active_subscription_ids(
            self.db
        )

        self.assertEqual(result, [6, 7])


    def test_no_active_subscriptions(self):

        self.db.scalars.return_value.all.return_value = []

        result = get_active_subscription_ids(
            self.db
        )

        self.assertEqual(result, [])


    def test_subscription_not_found(self):

        self.db.get.return_value = None

        self.assertFalse(
            requires_invoice(self.db, 99999)
        )


    def test_trial_subscription_skipped(self):

        self.subscription.status = "trial"

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_cancelled_subscription_skipped(self):

        self.subscription.status = "cancelled"

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_paused_subscription_skipped(self):

        self.subscription.status = "paused"

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_past_due_subscription_skipped(self):

        self.subscription.status = "past_due"

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_future_subscription_start(self):

        self.subscription.start_date = (
            self.today + timedelta(days=5)
        )

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_future_trial_end(self):

        self.subscription.trial_end_date = (
            self.today + timedelta(days=7)
        )

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_first_billing_cycle_required(self):

        self.db.scalar.return_value = None

        self.assertTrue(
            requires_invoice(self.db, 6)
        )


    def test_future_billing_cycle_skipped(self):

        self.cycle.cycle_start_date = (
            self.today + timedelta(days=5)
        )

        self.db.scalar.return_value = (
            self.cycle
        )

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


    def test_renewal_due_today(self):

        self.cycle.renewal_date = self.today

        self.db.scalar.return_value = (
            self.cycle
        )

        self.assertTrue(
            requires_invoice(self.db, 6)
        )


    def test_overdue_renewal(self):

        self.cycle.cycle_start_date = (
            self.today - timedelta(days=31)
        )

        self.cycle.renewal_date = (
            self.today - timedelta(days=1)
        )

        self.db.scalar.return_value = (
            self.cycle
        )

        self.assertTrue(
            requires_invoice(self.db, 6)
        )


    def test_current_cycle_without_invoice(self):

        self.db.scalar.side_effect = [
            self.cycle,
            None
        ]

        self.assertTrue(
            requires_invoice(self.db, 6)
        )


    def test_existing_invoice_skipped(self):

        self.db.scalar.side_effect = [
            self.cycle,
            1
        ]

        self.assertFalse(
            requires_invoice(self.db, 6)
        )


# ==========================================
# AUTOMATIC BILLING PROCESS TESTS
# ==========================================

class TestAutomaticBillingProcess(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        self.invoice = SimpleNamespace(
            id=1,
            invoice_number="BF-INV-TEST-001"
        )

        module = (
            "app.services.automatic_billing_service"
        )

        self.session_patcher = patch(
            f"{module}.SessionLocal"
        )

        self.active_patcher = patch(
            f"{module}.get_active_subscription_ids"
        )

        self.eligibility_patcher = patch(
            f"{module}.requires_invoice"
        )

        self.invoice_patcher = patch(
            f"{module}.generate_invoice"
        )

        self.settings_patcher = patch(
            f"{module}.settings"
        )

        self.mock_session = (
            self.session_patcher.start()
        )

        self.mock_active = (
            self.active_patcher.start()
        )

        self.mock_eligibility = (
            self.eligibility_patcher.start()
        )

        self.mock_invoice = (
            self.invoice_patcher.start()
        )

        self.mock_settings = (
            self.settings_patcher.start()
        )

        self.addCleanup(
            self.session_patcher.stop
        )

        self.addCleanup(
            self.active_patcher.stop
        )

        self.addCleanup(
            self.eligibility_patcher.stop
        )

        self.addCleanup(
            self.invoice_patcher.stop
        )

        self.addCleanup(
            self.settings_patcher.stop
        )

        self.mock_session.return_value \
            .__enter__.return_value = self.db

        self.mock_active.return_value = [6, 7]

        self.mock_eligibility.return_value = True

        self.mock_invoice.return_value = (
            self.invoice
        )

        self.mock_settings.BILLING_DEFAULT_TAX_RATE = (
            Decimal("18.00")
        )

        self.mock_settings.BILLING_SYSTEM_ACTOR = (
            "system@billflow.local"
        )


    def test_no_active_subscriptions(self):

        self.mock_active.return_value = []

        result = run_automatic_billing()

        self.assertEqual(
            result["total_subscriptions"], 0
        )

        self.assertEqual(result["generated"], 0)

        self.mock_invoice.assert_not_called()


    def test_default_dry_run(self):

        result = run_automatic_billing()

        self.assertTrue(result["dry_run"])

        self.assertEqual(result["eligible"], 2)

        self.assertEqual(result["generated"], 0)

        self.mock_invoice.assert_not_called()


    def test_dry_run_does_not_commit(self):

        run_automatic_billing(dry_run=True)

        self.db.commit.assert_not_called()

        self.db.add.assert_not_called()

        self.mock_invoice.assert_not_called()


    def test_all_subscriptions_skipped(self):

        self.mock_eligibility.return_value = False

        result = run_automatic_billing(
            dry_run=False
        )

        self.assertEqual(result["skipped"], 2)

        self.assertEqual(result["generated"], 0)

        self.mock_invoice.assert_not_called()


    def test_successful_invoice_generation(self):

        self.mock_active.return_value = [6]

        result = run_automatic_billing(
            dry_run=False
        )

        self.assertEqual(result["generated"], 1)

        self.assertEqual(result["failed"], 0)

        self.assertEqual(result["invoice_ids"], [1])

        self.mock_invoice.assert_called_once_with(
            db=self.db,
            subscription_id=6,
            tax_rate=Decimal("18.00"),
            performed_by="system@billflow.local"
        )


    def test_multiple_invoice_generation(self):

        self.mock_invoice.side_effect = [
            SimpleNamespace(
                id=1,
                invoice_number="BF-INV-TEST-001"
            ),
            SimpleNamespace(
                id=2,
                invoice_number="BF-INV-TEST-002"
            )
        ]

        result = run_automatic_billing(
            dry_run=False
        )

        self.assertEqual(result["generated"], 2)

        self.assertEqual(
            result["invoice_ids"], [1, 2]
        )


    def test_mixed_eligibility(self):

        self.mock_eligibility.side_effect = [
            True,
            False
        ]

        result = run_automatic_billing(
            dry_run=False
        )

        self.assertEqual(result["eligible"], 1)

        self.assertEqual(result["generated"], 1)

        self.assertEqual(result["skipped"], 1)


    def test_http_exception_handling(self):

        self.mock_active.return_value = [6]

        self.mock_invoice.side_effect = (
            HTTPException(
                status_code=409,
                detail="Billing conflict"
            )
        )

        result = run_automatic_billing(
            dry_run=False
        )

        self.assertEqual(result["failed"], 1)

        self.assertEqual(result["generated"], 0)

        self.assertEqual(
            result["errors"][0]["status_code"],
            409
        )

        self.db.rollback.assert_called_once()


    def test_unexpected_exception_handling(self):

        self.mock_active.return_value = [6]

        self.mock_invoice.side_effect = (
            RuntimeError("Database error")
        )

        with self.assertLogs(
            "app.services.automatic_billing_service",
            level="ERROR"
        ):

            result = run_automatic_billing(
                dry_run=False
            )

        self.assertEqual(result["failed"], 1)

        self.assertEqual(
            result["errors"][0]["detail"],
            "Unexpected billing error"
        )

        self.db.rollback.assert_called_once()


    def test_failure_does_not_stop_other_subscriptions(self):

        self.mock_invoice.side_effect = [
            HTTPException(
                status_code=409,
                detail="Billing conflict"
            ),
            self.invoice
        ]

        result = run_automatic_billing(
            dry_run=False
        )

        self.assertEqual(result["failed"], 1)

        self.assertEqual(result["generated"], 1)

        self.assertEqual(
            self.mock_invoice.call_count, 2
        )


    def test_execution_summary(self):

        result = run_automatic_billing()

        self.assertIn("started_at", result)

        self.assertIn("finished_at", result)

        self.assertIn("duration_seconds", result)

        self.assertGreaterEqual(
            result["duration_seconds"], 0
        )

        self.assertEqual(
            result["eligible_subscription_ids"],
            [6, 7]
        )


if __name__ == "__main__":

    unittest.main()
