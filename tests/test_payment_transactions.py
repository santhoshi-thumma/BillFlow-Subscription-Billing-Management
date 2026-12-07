"""
BillFlow - Subscription Billing Management

Payment Transaction and Rollback Tests
Milestone 2 - Task 3
"""

import unittest

from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    Subscription,
    Payment,
    WebhookEvent,
    AuditLog,
)

from app.schemas import PaymentProcessRequest

from app.services.payment_service import (
    process_payment,
)

from app.services.mock_payment_gateway import (
    GatewayPaymentResult,
)


SERVICE = "app.services.payment_service"


class TestPaymentTransactions(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.now = datetime.now(timezone.utc)

        self.invoice = Invoice(
            id=1,
            subscription_id=6,
            total_amount=Decimal("2122.82"),
            status="unpaid",
        )

        self.subscription = Subscription(
            id=6,
            status="active",
        )

        self.request = PaymentProcessRequest(
            invoice_id=1,
            amount="2122.82",
            payment_method="mock_upi",
            request_id="billflow-transaction-001",
        )

        self.actor = "test@billflow.local"

        self.success_result = GatewayPaymentResult(
            gateway_transaction_id="BF-GW-TEST-001",
            amount=Decimal("2122.82"),
            payment_method="mock_upi",
            status="success",
            event_type="payment_success",
            event_id="BF-EVT-TEST-001",
            event_timestamp=self.now,
        )

        self.failure_result = GatewayPaymentResult(
            gateway_transaction_id="BF-GW-TEST-002",
            amount=Decimal("2122.82"),
            payment_method="mock_upi",
            status="failed",
            event_type="payment_failed",
            event_id="BF-EVT-TEST-002",
            event_timestamp=self.now,
            failure_reason="Simulated payment declined",
        )

        self.added_records = []

        self.db.add.side_effect = (
            self.added_records.append
        )

        self.db.flush.side_effect = (
            self.simulate_flush
        )

        self.db.scalar.return_value = None

        self.lock_patcher = patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        )

        self.mock_lock = self.lock_patcher.start()

        self.addCleanup(
            self.lock_patcher.stop
        )

        self.gateway_patcher = patch(
            f"{SERVICE}.process_mock_payment",
            return_value=self.success_result,
        )

        self.mock_gateway = (
            self.gateway_patcher.start()
        )

        self.addCleanup(
            self.gateway_patcher.stop
        )

    # Simulate database-generated fields.
    def simulate_flush(self):

        for record in self.added_records:

            if isinstance(record, Payment):

                if record.id is None:

                    record.id = 101

                if record.created_at is None:

                    record.created_at = self.now

                record.updated_at = self.now

    def execute_payment(self):

        return process_payment(
            db=self.db,
            request=self.request,
            performed_by=self.actor,
        )

    # ========================================================
    # TEST 1 - SUCCESSFUL PAYMENT
    # ========================================================

    def test_successful_payment_commits(self):

        response = self.execute_payment()

        self.assertEqual(
            response.payment.status.value,
            "success",
        )

        self.assertEqual(
            self.invoice.status,
            "paid",
        )

        self.assertEqual(
            self.subscription.status,
            "active",
        )

        self.assertFalse(
            response.duplicate_request
        )

        self.assertTrue(
            any(
                isinstance(record, Payment)
                for record in self.added_records
            )
        )

        self.assertTrue(
            any(
                isinstance(record, WebhookEvent)
                for record in self.added_records
            )
        )

        self.assertTrue(
            any(
                isinstance(record, AuditLog)
                for record in self.added_records
            )
        )

        self.db.commit.assert_called_once()

        self.db.rollback.assert_not_called()

    # ========================================================
    # TEST 2 - FAILED PAYMENT
    # ========================================================

    def test_failed_payment_commits(self):

        self.mock_gateway.return_value = (
            self.failure_result
        )

        response = self.execute_payment()

        self.assertEqual(
            response.payment.status.value,
            "failed",
        )

        self.assertEqual(
            self.invoice.status,
            "failed",
        )

        self.assertEqual(
            self.subscription.status,
            "past_due",
        )

        self.assertEqual(
            response.payment.failure_reason,
            "Simulated payment declined",
        )

        self.db.commit.assert_called_once()

        self.db.rollback.assert_not_called()

    # ========================================================
    # TEST 3 - INVOICE NOT FOUND
    # ========================================================

    def test_missing_invoice_rolls_back(self):

        self.mock_lock.side_effect = HTTPException(
            status_code=404,
            detail="Invoice not found",
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            self.execute_payment()

        self.assertEqual(
            context.exception.status_code,
            404,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

        self.mock_gateway.assert_not_called()

    # ========================================================
    # TEST 4 - INCORRECT PAYMENT AMOUNT
    # ========================================================

    def test_incorrect_amount_rolls_back(self):

        self.request = PaymentProcessRequest(
            invoice_id=1,
            amount="100.00",
            payment_method="mock_upi",
            request_id="billflow-transaction-002",
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            self.execute_payment()

        self.assertEqual(
            context.exception.status_code,
            422,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

        self.mock_gateway.assert_not_called()

    # ========================================================
    # TEST 5 - ALREADY PAID INVOICE
    # ========================================================

    def test_paid_invoice_rolls_back(self):

        self.invoice.status = "paid"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.execute_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

        self.mock_gateway.assert_not_called()

    # ========================================================
    # TEST 6 - GATEWAY EXCEPTION
    # ========================================================

    def test_gateway_exception_rolls_back(self):

        self.mock_gateway.side_effect = RuntimeError(
            "Simulated gateway exception"
        )

        with self.assertRaises(RuntimeError):

            self.execute_payment()

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

    # ========================================================
    # TEST 7 - DATABASE INTEGRITY ERROR
    # ========================================================

    def test_integrity_error_rolls_back(self):

        self.db.flush.side_effect = IntegrityError(
            "INSERT INTO payments",
            {},
            Exception("Duplicate payment"),
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            self.execute_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

    # ========================================================
    # TEST 8 - COMMIT EXCEPTION
    # ========================================================

    def test_commit_exception_rolls_back(self):

        self.db.commit.side_effect = RuntimeError(
            "Simulated database commit failure"
        )

        with self.assertRaises(RuntimeError):

            self.execute_payment()

        self.db.commit.assert_called_once()

        self.db.rollback.assert_called_once()

    # ========================================================
    # TEST 9 - DUPLICATE PAYMENT REQUEST
    # ========================================================

    def test_duplicate_returns_existing_payment(self):

        existing_payment = Payment(
            id=101,
            invoice_id=1,
            payment_reference="BF-PAY-TEST-001",
            request_id=self.request.request_id,
            gateway_transaction_id="BF-GW-TEST-001",
            amount=Decimal("2122.82"),
            payment_method="mock_upi",
            status="success",
            payment_date=self.now,
            created_at=self.now,
            updated_at=self.now,
        )

        self.invoice.status = "paid"

        self.db.scalar.side_effect = [
            existing_payment,
            "BF-EVT-TEST-001",
        ]

        response = self.execute_payment()

        self.assertTrue(
            response.duplicate_request
        )

        self.assertEqual(
            response.payment.id,
            101,
        )

        self.assertEqual(
            response.webhook_event_id,
            "BF-EVT-TEST-001",
        )

        self.mock_gateway.assert_not_called()

        self.db.add.assert_not_called()

        self.db.commit.assert_called_once()

        self.db.rollback.assert_not_called()

    # ========================================================
    # TEST 10 - CONFLICTING REQUEST IDENTIFIER
    # ========================================================

    def test_conflicting_request_rolls_back(self):

        existing_payment = Payment(
            id=101,
            invoice_id=1,
            request_id=self.request.request_id,
            amount=Decimal("500.00"),
            payment_method="mock_upi",
            status="success",
        )

        self.db.scalar.return_value = (
            existing_payment
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            self.execute_payment()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

        self.mock_gateway.assert_not_called()


if __name__ == "__main__":

    unittest.main()