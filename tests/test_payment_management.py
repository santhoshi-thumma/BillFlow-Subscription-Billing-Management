
"""
BillFlow - Subscription Billing Management

Automated Payment Management and Refund Tests
Milestone 2 - Task 3
"""

import unittest

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException

from app.services.payment_management_service import (
    calculate_payment_success_rate,
    validate_payment_history_filters,
    build_payment_search_pattern,
    get_payment_summary,
)

from app.services.refund_service import (
    normalize_refund_reason,
    validate_refund_eligibility,
    validate_duplicate_refund,
    generate_refund_request_id,
)


# ============================================================
# PAYMENT FINANCIAL CALCULATION TESTS
# ============================================================

class TestPaymentCalculations(unittest.TestCase):

    def test_success_rate(self):
        result = calculate_payment_success_rate(1, 1, 0)
        self.assertEqual(result, Decimal("50.00"))

    def test_all_successful(self):
        result = calculate_payment_success_rate(5, 0, 0)
        self.assertEqual(result, Decimal("100.00"))

    def test_all_failed(self):
        result = calculate_payment_success_rate(0, 5, 0)
        self.assertEqual(result, Decimal("0.00"))

    def test_no_payments(self):
        result = calculate_payment_success_rate(0, 0, 0)
        self.assertEqual(result, Decimal("0.00"))

    def test_refunded_payment_success_rate(self):
        result = calculate_payment_success_rate(0, 1, 1)
        self.assertEqual(result, Decimal("50.00"))

    def test_success_rate_rounding(self):
        result = calculate_payment_success_rate(2, 1, 0)
        self.assertEqual(result, Decimal("66.67"))

    def test_financial_summary_after_refund(self):

        db = MagicMock()

        db.execute.return_value.one.return_value = (
            SimpleNamespace(
                total_payments=2,
                successful_payments=0,
                failed_payments=1,
                pending_payments=0,
                refunded_payments=1,
                total_collected=Decimal("2122.82"),
                total_refunded=Decimal("2122.82"),
            )
        )

        result = get_payment_summary(db)

        self.assertEqual(result.total_payments, 2)

        self.assertEqual(
            result.total_collected,
            Decimal("2122.82"),
        )

        self.assertEqual(
            result.total_refunded,
            Decimal("2122.82"),
        )

        self.assertEqual(
            result.net_collected,
            Decimal("0.00"),
        )

        self.assertEqual(
            result.success_rate,
            Decimal("50.00"),
        )


# ============================================================
# PAYMENT HISTORY VALIDATION TESTS
# ============================================================

class TestPaymentHistoryValidation(unittest.TestCase):

    def test_valid_pagination(self):
        validate_payment_history_filters(
            skip=0,
            limit=50,
        )

    def test_negative_skip(self):

        with self.assertRaises(HTTPException) as error:

            validate_payment_history_filters(
                skip=-1,
                limit=50,
            )

        self.assertEqual(error.exception.status_code, 422)

    def test_zero_limit(self):

        with self.assertRaises(HTTPException) as error:

            validate_payment_history_filters(
                skip=0,
                limit=0,
            )

        self.assertEqual(error.exception.status_code, 422)

    def test_excessive_limit(self):

        with self.assertRaises(HTTPException) as error:

            validate_payment_history_filters(
                skip=0,
                limit=101,
            )

        self.assertEqual(error.exception.status_code, 422)

    def test_valid_date_range(self):

        validate_payment_history_filters(
            skip=0,
            limit=50,
            from_date=date(2026, 12, 5),
            to_date=date(2026, 12, 6),
        )

    def test_invalid_date_range(self):

        with self.assertRaises(HTTPException) as error:

            validate_payment_history_filters(
                skip=0,
                limit=50,
                from_date=date(2026, 12, 6),
                to_date=date(2026, 12, 5),
            )

        self.assertEqual(error.exception.status_code, 422)

    def test_search_normalization(self):

        self.assertEqual(
            build_payment_search_pattern(" Rahul "),
            "%Rahul%",
        )

    def test_search_wildcard_escaping(self):

        self.assertEqual(
            build_payment_search_pattern("50%_OFF"),
            r"%50\%\_OFF%",
        )

    def test_excessive_search_length(self):

        with self.assertRaises(HTTPException) as error:

            build_payment_search_pattern("A" * 151)

        self.assertEqual(error.exception.status_code, 422)


# ============================================================
# REFUND ELIGIBILITY TESTS
# ============================================================

class TestRefundEligibility(unittest.TestCase):

    def setUp(self):

        self.payment = SimpleNamespace(
            id=2,
            status="success",
            amount=Decimal("2122.82"),
            refunded_at=None,
            gateway_transaction_id="BF-GW-TEST-001",
            payment_date=datetime.now(timezone.utc),
        )

        self.invoice = SimpleNamespace(
            id=1,
            status="paid",
            total_amount=Decimal("2122.82"),
        )

    def assert_refund_rejected(self):

        with self.assertRaises(HTTPException) as error:

            validate_refund_eligibility(
                self.payment,
                self.invoice,
            )

        self.assertEqual(error.exception.status_code, 409)

    def test_valid_refund(self):

        validate_refund_eligibility(
            self.payment,
            self.invoice,
        )

    def test_failed_payment(self):

        self.payment.status = "failed"
        self.assert_refund_rejected()

    def test_pending_payment(self):

        self.payment.status = "pending"
        self.assert_refund_rejected()

    def test_already_refunded_payment(self):

        self.payment.status = "refunded"
        self.assert_refund_rejected()

    def test_unpaid_invoice(self):

        self.invoice.status = "unpaid"
        self.assert_refund_rejected()

    def test_amount_mismatch(self):

        self.payment.amount = Decimal("100.00")
        self.assert_refund_rejected()

    def test_missing_gateway_identifier(self):

        self.payment.gateway_transaction_id = None
        self.assert_refund_rejected()

    def test_missing_payment_timestamp(self):

        self.payment.payment_date = None
        self.assert_refund_rejected()

    def test_existing_refund_timestamp(self):

        self.payment.refunded_at = datetime.now(
            timezone.utc
        )

        self.assert_refund_rejected()


# ============================================================
# REFUND REQUEST VALIDATION TESTS
# ============================================================

class TestRefundRequestValidation(unittest.TestCase):

    def test_reason_normalization(self):

        result = normalize_refund_reason(
            "  Customer requested refund  "
        )

        self.assertEqual(
            result,
            "Customer requested refund",
        )

    def test_empty_reason(self):

        with self.assertRaises(HTTPException) as error:

            normalize_refund_reason("")

        self.assertEqual(error.exception.status_code, 422)

    def test_whitespace_reason(self):

        with self.assertRaises(HTTPException) as error:

            normalize_refund_reason("     ")

        self.assertEqual(error.exception.status_code, 422)

    def test_short_reason(self):

        with self.assertRaises(HTTPException) as error:

            normalize_refund_reason("AB")

        self.assertEqual(error.exception.status_code, 422)

    def test_excessive_reason_length(self):

        with self.assertRaises(HTTPException) as error:

            normalize_refund_reason("A" * 256)

        self.assertEqual(error.exception.status_code, 422)

    def test_generated_request_identifier(self):

        request_id = generate_refund_request_id()

        self.assertTrue(
            request_id.startswith("BF-REF-")
        )

        self.assertLessEqual(len(request_id), 64)

    def test_unique_request_identifiers(self):

        identifiers = {
            generate_refund_request_id()
            for _ in range(100)
        }

        self.assertEqual(len(identifiers), 100)


# ============================================================
# REFUND IDEMPOTENCY VALIDATION TESTS
# ============================================================

class TestRefundIdempotency(unittest.TestCase):

    def setUp(self):

        self.refund = SimpleNamespace(
            payment_id=2,
            reason="Customer requested refund",
            performed_by="admin@example.com",
        )

    def test_identical_refund_request(self):

        validate_duplicate_refund(
            self.refund,
            2,
            "Customer requested refund",
            "admin@example.com",
        )

    def test_different_payment(self):

        with self.assertRaises(HTTPException) as error:

            validate_duplicate_refund(
                self.refund,
                3,
                "Customer requested refund",
                "admin@example.com",
            )

        self.assertEqual(error.exception.status_code, 409)

    def test_different_reason(self):

        with self.assertRaises(HTTPException) as error:

            validate_duplicate_refund(
                self.refund,
                2,
                "Different reason",
                "admin@example.com",
            )

        self.assertEqual(error.exception.status_code, 409)

    def test_different_authenticated_user(self):

        with self.assertRaises(HTTPException) as error:

            validate_duplicate_refund(
                self.refund,
                2,
                "Customer requested refund",
                "another@example.com",
            )

        self.assertEqual(error.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main(verbosity=2)
