import unittest

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.services import customer_history_service as service


class TestCustomerHistoryService(unittest.TestCase):

    def setUp(self):
        self.db = MagicMock()

        self.customer = SimpleNamespace(
            id=1,
            name="Test Customer",
            email="customer@example.com",
            company_name="Test Technologies"
        )

    def make_records(
        self,
        subscriptions=None,
        invoices=None,
        payments=None,
        refunds=None
    ):
        return {
            "customer": self.customer,
            "subscriptions": subscriptions or [],
            "invoices": invoices or [],
            "payments": payments or [],
            "refunds": refunds or [],
            "audit_logs": []
        }

    # TEST 1: Valid decimal amount
    def test_valid_amount(self):
        self.assertEqual(
            service.parse_timeline_amount("1199.50"),
            Decimal("1199.50")
        )

    # TEST 2: Negative financial adjustment
    def test_negative_amount(self):
        self.assertEqual(
            service.parse_timeline_amount("-580.65"),
            Decimal("-580.65")
        )

    # TEST 3: Zero amount
    def test_zero_amount(self):
        self.assertEqual(
            service.parse_timeline_amount(0),
            Decimal("0")
        )

    # TEST 4: Invalid amounts
    def test_invalid_amounts(self):
        for value in [
            None, "", "invalid", True,
            "NaN", "Infinity", "-Infinity"
        ]:
            with self.subTest(value=value):
                self.assertIsNone(
                    service.parse_timeline_amount(value)
                )

    # TEST 5: Valid timeline IDs
    def test_valid_ids(self):
        for value in [1, "1", 25, "25"]:
            with self.subTest(value=value):
                self.assertEqual(
                    service.parse_timeline_id(value),
                    int(value)
                )

    # TEST 6: Invalid timeline IDs
    def test_invalid_ids(self):
        for value in [
            None, 0, -1, True, False,
            "", "invalid", "1.5"
        ]:
            with self.subTest(value=value):
                self.assertIsNone(
                    service.parse_timeline_id(value)
                )

    # TEST 7: Valid audit snapshot
    def test_valid_audit_snapshot(self):
        snapshot = {
            "plan_id": 5,
            "status": "active"
        }

        self.assertEqual(
            service.get_audit_snapshot(snapshot),
            snapshot
        )

    # TEST 8: Invalid audit snapshots
    def test_invalid_audit_snapshots(self):
        for value in [None, [], "invalid", 123]:
            with self.subTest(value=value):
                self.assertEqual(
                    service.get_audit_snapshot(value),
                    {}
                )

    # TEST 9: Naive timestamp normalization
    def test_naive_timestamp(self):
        timestamp = datetime(2026, 12, 5, 10, 30)

        result = service.normalize_timestamp(timestamp)

        self.assertEqual(
            result,
            timestamp.replace(tzinfo=timezone.utc)
        )

    # TEST 10: Timezone conversion
    def test_timezone_conversion(self):
        ist = timezone(
            timedelta(hours=5, minutes=30)
        )

        timestamp = datetime(
            2026, 12, 5, 15, 30,
            tzinfo=ist
        )

        result = service.normalize_timestamp(timestamp)

        self.assertEqual(
            result,
            datetime(
                2026, 12, 5, 10, 0,
                tzinfo=timezone.utc
            )
        )

    # TEST 11: Empty customer activity
    @patch.object(
        service,
        "fetch_customer_billing_records"
    )
    def test_empty_customer_activity(self, mock_fetch):

        mock_fetch.return_value = self.make_records()

        result = service.get_customer_activity_summary(
            self.db, 1
        )

        self.assertEqual(result.customer_id, 1)
        self.assertEqual(result.total_subscriptions, 0)
        self.assertEqual(result.total_invoices, 0)
        self.assertEqual(result.total_payments, 0)
        self.assertEqual(result.refunds, 0)

        for field in [
            "total_billed",
            "total_paid",
            "total_refunded",
            "net_paid",
            "total_outstanding"
        ]:
            self.assertEqual(
                getattr(result, field),
                Decimal("0.00")
            )

    # TEST 12: Subscription activity counts
    @patch.object(
        service,
        "fetch_customer_billing_records"
    )
    def test_subscription_counts(self, mock_fetch):

        mock_fetch.return_value = self.make_records(
            subscriptions=[
                SimpleNamespace(status="active"),
                SimpleNamespace(status="trial"),
                SimpleNamespace(status="cancelled"),
                SimpleNamespace(status="past_due"),
                SimpleNamespace(status="paused")
            ]
        )

        result = service.get_customer_activity_summary(
            self.db, 1
        )

        self.assertEqual(result.total_subscriptions, 5)
        self.assertEqual(result.active_subscriptions, 1)
        self.assertEqual(result.trial_subscriptions, 1)
        self.assertEqual(result.cancelled_subscriptions, 1)
        self.assertEqual(result.past_due_subscriptions, 1)
        self.assertEqual(result.paused_subscriptions, 1)

    # TEST 13: Invoice financial calculations
    @patch.object(
        service,
        "fetch_customer_billing_records"
    )
    def test_invoice_financial_summary(self, mock_fetch):

        mock_fetch.return_value = self.make_records(
            invoices=[
                SimpleNamespace(
                    status="paid",
                    total_amount=Decimal("1000.00")
                ),
                SimpleNamespace(
                    status="unpaid",
                    total_amount=Decimal("500.00")
                ),
                SimpleNamespace(
                    status="failed",
                    total_amount=Decimal("200.00")
                ),
                SimpleNamespace(
                    status="draft",
                    total_amount=Decimal("300.00")
                ),
                SimpleNamespace(
                    status="void",
                    total_amount=Decimal("400.00")
                )
            ]
        )

        result = service.get_customer_activity_summary(
            self.db, 1
        )

        self.assertEqual(result.total_invoices, 5)

        self.assertEqual(
            result.total_billed,
            Decimal("1700.00")
        )

        self.assertEqual(
            result.total_outstanding,
            Decimal("700.00")
        )

    # TEST 14: Payment and refund calculations
    @patch.object(
        service,
        "fetch_customer_billing_records"
    )
    def test_payment_refund_summary(self, mock_fetch):

        mock_fetch.return_value = self.make_records(
            payments=[
                SimpleNamespace(
                    status="success",
                    amount=Decimal("1000.00")
                ),
                SimpleNamespace(
                    status="refunded",
                    amount=Decimal("500.00")
                ),
                SimpleNamespace(
                    status="failed",
                    amount=Decimal("200.00")
                ),
                SimpleNamespace(
                    status="pending",
                    amount=Decimal("300.00")
                )
            ],
            refunds=[
                SimpleNamespace(
                    amount=Decimal("500.00")
                )
            ]
        )

        result = service.get_customer_activity_summary(
            self.db, 1
        )

        self.assertEqual(result.total_payments, 4)
        self.assertEqual(result.successful_payments, 1)
        self.assertEqual(result.failed_payments, 1)
        self.assertEqual(result.pending_payments, 1)
        self.assertEqual(result.refunded_payments, 1)
        self.assertEqual(result.refunds, 1)

        self.assertEqual(
            result.total_paid,
            Decimal("1500.00")
        )

        self.assertEqual(
            result.total_refunded,
            Decimal("500.00")
        )

        self.assertEqual(
            result.net_paid,
            Decimal("1000.00")
        )

    # TEST 15: Inconsistent refund records
    @patch.object(
        service,
        "fetch_customer_billing_records"
    )
    def test_inconsistent_refunds(self, mock_fetch):

        mock_fetch.return_value = self.make_records(
            refunds=[
                SimpleNamespace(
                    amount=Decimal("500.00")
                )
            ]
        )

        with self.assertRaises(HTTPException) as error:
            service.get_customer_activity_summary(
                self.db, 1
            )

        self.assertEqual(
            error.exception.status_code,
            500
        )

    # TEST 16: Invalid customer ID
    def test_invalid_customer_id(self):

        for customer_id in [0, -1]:
            with self.subTest(customer_id=customer_id):

                with self.assertRaises(
                    HTTPException
                ) as error:
                    service.get_customer_activity_summary(
                        self.db, customer_id
                    )

                self.assertEqual(
                    error.exception.status_code,
                    422
                )

    # TEST 17: Invalid subscription ID
    def test_invalid_subscription_id(self):

        with self.assertRaises(HTTPException) as error:
            service.get_subscription_history(
                self.db, 0
            )

        self.assertEqual(
            error.exception.status_code,
            422
        )

    # TEST 18: Subscription not found
    def test_subscription_not_found(self):

        self.db.get.return_value = None

        with self.assertRaises(HTTPException) as error:
            service.get_subscription_history(
                self.db, 999999
            )

        self.assertEqual(
            error.exception.status_code,
            404
        )

    # TEST 19: Customer not found
    @patch.object(
        service,
        "fetch_customer_billing_records"
    )
    def test_customer_not_found(self, mock_fetch):

        mock_fetch.side_effect = HTTPException(
            status_code=404,
            detail="Customer not found"
        )

        with self.assertRaises(HTTPException) as error:
            service.get_customer_activity_summary(
                self.db, 999999
            )

        self.assertEqual(
            error.exception.status_code,
            404
        )


if __name__ == "__main__":
    unittest.main()