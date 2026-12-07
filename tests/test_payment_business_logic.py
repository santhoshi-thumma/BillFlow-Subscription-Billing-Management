"""
BillFlow - Subscription Billing Management

Payment Business Logic Tests
Milestone 2 - Task 3
"""

import unittest

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    Payment,
    Subscription,
    AuditLog,
)

from app.services.payment_service import (
    validate_invoice_payment,
    update_subscription_after_payment,
)


# ============================================================
# INVOICE PAYMENT ELIGIBILITY TESTS
# ============================================================

class TestInvoicePaymentEligibility(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.db.scalar.return_value = None

        self.invoice = Invoice(
            id=1,
            subscription_id=6,
            total_amount=Decimal("2122.82"),
            status="unpaid",
        )

        self.amount = Decimal("2122.82")

    def validate_payment(self):

        return validate_invoice_payment(
            db=self.db,
            invoice=self.invoice,
            amount=self.amount,
        )

    # TEST 1
    def test_unpaid_invoice_allowed(self):

        self.invoice.status = "unpaid"

        self.assertIsNone(
            self.validate_payment()
        )

    # TEST 2
    def test_failed_invoice_retry_allowed(self):

        self.invoice.status = "failed"

        self.assertIsNone(
            self.validate_payment()
        )

    # TEST 3
    def test_draft_invoice_rejected(self):

        self.invoice.status = "draft"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 4
    def test_void_invoice_rejected(self):

        self.invoice.status = "void"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 5
    def test_paid_invoice_rejected(self):

        self.invoice.status = "paid"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 6
    def test_existing_successful_payment_rejected(self):

        self.db.scalar.return_value = 101

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        self.assertIn(
            "successful payment",
            context.exception.detail,
        )

    # TEST 7
    def test_existing_pending_payment_rejected(self):

        self.db.scalar.side_effect = [
            None,
            102,
        ]

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        self.assertIn(
            "pending",
            context.exception.detail,
        )

    # TEST 8
    def test_underpayment_rejected(self):

        self.amount = Decimal("1000.00")

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            422,
        )

    # TEST 9
    def test_overpayment_rejected(self):

        self.amount = Decimal("3000.00")

        with self.assertRaises(
            HTTPException
        ) as context:

            self.validate_payment()

        self.assertEqual(
            context.exception.status_code,
            422,
        )

    # TEST 10
    def test_exact_invoice_amount_allowed(self):

        self.amount = Decimal("2122.82")

        self.assertIsNone(
            self.validate_payment()
        )


# ============================================================
# SUBSCRIPTION PAYMENT TRANSITION TESTS
# ============================================================

class TestSubscriptionPaymentTransitions(
    unittest.TestCase
):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.db.scalar.return_value = None

        self.now = datetime.now(timezone.utc)

        self.subscription = Subscription(
            id=6,
            status="active",
        )

        self.invoice = Invoice(
            id=1,
            subscription_id=6,
            total_amount=Decimal("2122.82"),
            status="paid",
        )

        self.payment = Payment(
            id=101,
            invoice_id=1,
            amount=Decimal("2122.82"),
            status="success",
        )

    def update_subscription(self):

        update_subscription_after_payment(
            db=self.db,

            subscription=self.subscription,

            payment=self.payment,

            invoice=self.invoice,

            performed_by="test@billflow.local",

            event_timestamp=self.now,
        )

    # TEST 11
    def test_active_success_remains_active(self):

        self.subscription.status = "active"

        self.payment.status = "success"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "active",
        )

        self.db.add.assert_not_called()

    # TEST 12
    def test_active_failure_becomes_past_due(self):

        self.subscription.status = "active"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "past_due",
        )

        self.db.add.assert_called_once()

    # TEST 13
    def test_past_due_success_recovers_subscription(self):

        self.subscription.status = "past_due"

        self.payment.status = "success"

        self.db.scalar.return_value = None

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "active",
        )

    # TEST 14
    def test_outstanding_invoice_prevents_recovery(self):

        self.subscription.status = "past_due"

        self.payment.status = "success"

        # Another outstanding invoice exists.
        self.db.scalar.return_value = 2

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "past_due",
        )

        self.db.add.assert_not_called()

    # TEST 15
    def test_past_due_failure_remains_past_due(self):

        self.subscription.status = "past_due"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "past_due",
        )

    # TEST 16
    def test_paused_success_remains_paused(self):

        self.subscription.status = "paused"

        self.payment.status = "success"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "paused",
        )

    # TEST 17
    def test_paused_failure_remains_paused(self):

        self.subscription.status = "paused"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "paused",
        )

    # TEST 18
    def test_cancelled_success_remains_cancelled(self):

        self.subscription.status = "cancelled"

        self.payment.status = "success"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "cancelled",
        )

    # TEST 19
    def test_cancelled_failure_remains_cancelled(self):

        self.subscription.status = "cancelled"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "cancelled",
        )

    # TEST 20
    def test_trial_success_remains_trial(self):

        self.subscription.status = "trial"

        self.payment.status = "success"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "trial",
        )

    # TEST 21
    def test_trial_failure_remains_trial(self):

        self.subscription.status = "trial"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status,
            "trial",
        )

    # TEST 22
    def test_status_change_timestamp_updated(self):

        self.subscription.status = "active"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.assertEqual(
            self.subscription.status_changed_at,
            self.now,
        )

    # TEST 23
    def test_subscription_audit_record_created(self):

        self.subscription.status = "active"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        audit = self.db.add.call_args.args[0]

        self.assertIsInstance(
            audit,
            AuditLog,
        )

        self.assertEqual(
            audit.entity_type,
            "subscription",
        )

        self.assertEqual(
            audit.entity_id,
            6,
        )

        self.assertEqual(
            audit.action,
            "status_changed",
        )

        self.assertEqual(
            audit.old_value["status"],
            "active",
        )

        self.assertEqual(
            audit.new_value["status"],
            "past_due",
        )

        self.assertEqual(
            audit.new_value["payment_id"],
            101,
        )

    # TEST 24
    def test_subscription_helper_does_not_commit(self):

        self.subscription.status = "active"

        self.payment.status = "failed"

        self.invoice.status = "failed"

        self.update_subscription()

        self.db.commit.assert_not_called()

        self.db.rollback.assert_not_called()


if __name__ == "__main__":

    unittest.main()