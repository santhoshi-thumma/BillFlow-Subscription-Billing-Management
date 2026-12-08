"""
BillFlow - Subscription Billing Management

Automated Failed Payment Monitoring Tests
Milestone 3 - Task 2
"""

import unittest

from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException

from app.services.payment_management_service import (
    calculate_retry_information,
    list_failed_payments,
)


# ============================================================
# RETRY POLICY TESTS
# ============================================================

class TestRetryPolicy(unittest.TestCase):

    def setUp(self):

        self.failure_time = datetime(
            2026, 12, 7, 10, 0,
            tzinfo=timezone.utc,
        )

    def test_first_retry_delay(self):

        result = calculate_retry_information(
            1, self.failure_time, self.failure_time
        )

        self.assertEqual(result["total_attempts"], 1)
        self.assertEqual(result["retry_attempt_count"], 0)
        self.assertEqual(result["max_retry_attempts"], 3)

        self.assertEqual(
            result["next_retry_date"],
            self.failure_time + timedelta(hours=24),
        )

        self.assertEqual(result["retry_status"], "waiting")
        self.assertFalse(result["retry_eligible"])

    def test_second_retry_delay(self):

        result = calculate_retry_information(
            2, self.failure_time, self.failure_time
        )

        self.assertEqual(result["retry_attempt_count"], 1)

        self.assertEqual(
            result["next_retry_date"],
            self.failure_time + timedelta(hours=48),
        )

    def test_third_retry_delay(self):

        result = calculate_retry_information(
            3, self.failure_time, self.failure_time
        )

        self.assertEqual(result["retry_attempt_count"], 2)

        self.assertEqual(
            result["next_retry_date"],
            self.failure_time + timedelta(hours=72),
        )

    def test_retry_limit_exhausted(self):

        result = calculate_retry_information(
            4, self.failure_time, self.failure_time
        )

        self.assertEqual(result["retry_attempt_count"], 3)
        self.assertEqual(result["retry_status"], "exhausted")
        self.assertIsNone(result["next_retry_date"])
        self.assertFalse(result["retry_eligible"])

    def test_attempts_above_retry_limit(self):

        result = calculate_retry_information(
            5, self.failure_time, self.failure_time
        )

        self.assertEqual(result["retry_attempt_count"], 4)
        self.assertEqual(result["retry_status"], "exhausted")
        self.assertIsNone(result["next_retry_date"])
        self.assertFalse(result["retry_eligible"])

    def test_retry_before_boundary(self):

        current_time = (
            self.failure_time
            + timedelta(hours=24)
            - timedelta(seconds=1)
        )

        result = calculate_retry_information(
            1, self.failure_time, current_time
        )

        self.assertEqual(result["retry_status"], "waiting")
        self.assertFalse(result["retry_eligible"])

    def test_retry_at_exact_boundary(self):

        current_time = (
            self.failure_time + timedelta(hours=24)
        )

        result = calculate_retry_information(
            1, self.failure_time, current_time
        )

        self.assertEqual(result["retry_status"], "ready")
        self.assertTrue(result["retry_eligible"])

    def test_retry_after_boundary(self):

        current_time = (
            self.failure_time + timedelta(hours=25)
        )

        result = calculate_retry_information(
            1, self.failure_time, current_time
        )

        self.assertEqual(result["retry_status"], "ready")
        self.assertTrue(result["retry_eligible"])

    def test_second_retry_boundary(self):

        current_time = (
            self.failure_time + timedelta(hours=48)
        )

        result = calculate_retry_information(
            2, self.failure_time, current_time
        )

        self.assertTrue(result["retry_eligible"])

    def test_third_retry_boundary(self):

        current_time = (
            self.failure_time + timedelta(hours=72)
        )

        result = calculate_retry_information(
            3, self.failure_time, current_time
        )

        self.assertTrue(result["retry_eligible"])

    def test_exhausted_retry_remains_ineligible(self):

        current_time = (
            self.failure_time + timedelta(days=30)
        )

        result = calculate_retry_information(
            4, self.failure_time, current_time
        )

        self.assertFalse(result["retry_eligible"])
        self.assertEqual(result["retry_status"], "exhausted")

    def test_zero_attempts_rejected(self):

        with self.assertRaises(ValueError):

            calculate_retry_information(
                0, self.failure_time
            )

    def test_negative_attempts_rejected(self):

        with self.assertRaises(ValueError):

            calculate_retry_information(
                -1, self.failure_time
            )

    def test_naive_datetime_normalization(self):

        naive_time = self.failure_time.replace(
            tzinfo=None
        )

        result = calculate_retry_information(
            1, naive_time, naive_time
        )

        self.assertEqual(
            result["next_retry_date"],
            self.failure_time + timedelta(hours=24),
        )


# ============================================================
# FAILED PAYMENT QUEUE SERVICE TESTS
# ============================================================

class TestFailedPaymentQueue(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        now = datetime.now(timezone.utc)

        self.payment = SimpleNamespace(
            id=1,
            invoice_id=3,
            payment_reference="BF-PAYMENT-TEST-001",
            request_id=None,
            gateway_transaction_id=None,
            amount=Decimal("2122.82"),
            payment_method="mock_card",
            status="failed",
            failure_reason="Test payment failure",
            payment_date=now,
            refunded_at=None,
            created_at=now,
            updated_at=now,
        )

        self.invoice = SimpleNamespace(
            id=3,
            invoice_number="BF-INV-TEST-001",
            customer_id=1,
            customer_name="Test Customer",
            customer_email="customer@example.com",
            subscription_id=5,
            plan_name="Business",
            total_amount=Decimal("2122.82"),
            status="failed",
        )

    def test_empty_failed_payment_queue(self):

        self.db.execute.return_value.all.return_value = []

        result = list_failed_payments(self.db)

        self.assertEqual(result, [])

    def test_failed_payment_response(self):

        self.db.execute.return_value.all.return_value = [
            (self.payment, self.invoice, 1)
        ]

        result = list_failed_payments(self.db)

        self.assertEqual(len(result), 1)

        payment = result[0]

        self.assertEqual(payment.invoice_id, 3)
        self.assertEqual(payment.customer_name, "Test Customer")
        self.assertEqual(payment.amount, Decimal("2122.82"))
        self.assertEqual(payment.total_attempts, 1)
        self.assertEqual(payment.retry_attempt_count, 0)
        self.assertEqual(payment.retry_status, "waiting")
        self.assertFalse(payment.retry_eligible)

    def test_multiple_attempt_response(self):

        self.db.execute.return_value.all.return_value = [
            (self.payment, self.invoice, 3)
        ]

        result = list_failed_payments(self.db)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].total_attempts, 3)
        self.assertEqual(result[0].retry_attempt_count, 2)

    def test_exhausted_payment_response(self):

        self.db.execute.return_value.all.return_value = [
            (self.payment, self.invoice, 4)
        ]

        result = list_failed_payments(self.db)

        self.assertEqual(result[0].retry_status, "exhausted")
        self.assertFalse(result[0].retry_eligible)
        self.assertIsNone(result[0].next_retry_date)

    def test_missing_payment_date_fallback(self):

        self.payment.payment_date = None

        self.db.execute.return_value.all.return_value = [
            (self.payment, self.invoice, 1)
        ]

        result = list_failed_payments(self.db)

        self.assertEqual(
            result[0].next_retry_date,
            self.payment.created_at + timedelta(hours=24),
        )

    def test_negative_skip_rejected(self):

        with self.assertRaises(HTTPException) as error:

            list_failed_payments(self.db, skip=-1)

        self.assertEqual(error.exception.status_code, 422)
        self.db.execute.assert_not_called()

    def test_zero_limit_rejected(self):

        with self.assertRaises(HTTPException) as error:

            list_failed_payments(self.db, limit=0)

        self.assertEqual(error.exception.status_code, 422)
        self.db.execute.assert_not_called()

    def test_excessive_limit_rejected(self):

        with self.assertRaises(HTTPException) as error:

            list_failed_payments(self.db, limit=101)

        self.assertEqual(error.exception.status_code, 422)
        self.db.execute.assert_not_called()

    def test_invalid_customer_id_rejected(self):

        with self.assertRaises(HTTPException) as error:

            list_failed_payments(self.db, customer_id=0)

        self.assertEqual(error.exception.status_code, 422)
        self.db.execute.assert_not_called()

    def test_invalid_date_range_rejected(self):

        with self.assertRaises(HTTPException) as error:

            list_failed_payments(
                self.db,
                from_date=date(2026, 12, 10),
                to_date=date(2026, 12, 1),
            )

        self.assertEqual(error.exception.status_code, 422)
        self.db.execute.assert_not_called()

    def test_excessive_search_length_rejected(self):

        with self.assertRaises(HTTPException) as error:

            list_failed_payments(
                self.db,
                search="A" * 151,
            )

        self.assertEqual(error.exception.status_code, 422)
        self.db.execute.assert_not_called()

    def test_valid_filters_accepted(self):

        self.db.execute.return_value.all.return_value = []

        result = list_failed_payments(
            self.db,
            search="Test Customer",
            customer_id=1,
            from_date=date(2026, 12, 1),
            to_date=date(2026, 12, 10),
            skip=0,
            limit=10,
        )

        self.assertEqual(result, [])
        self.db.execute.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)