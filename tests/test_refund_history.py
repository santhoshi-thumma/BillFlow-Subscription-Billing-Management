"""
BillFlow - Subscription Billing Management

Automated Refund History Tests
Milestone 3 - Task 2
"""

import unittest

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user

from app.services.refund_history_service import (
    list_refunds,
)


# ============================================================
# REFUND HISTORY SERVICE TESTS
# ============================================================

class TestRefundHistoryService(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        now = datetime.now(timezone.utc)

        self.refund = SimpleNamespace(
            id=1,
            payment_id=2,
            request_id="BF-REFUND-TEST-001",
            refund_reference="BF-RFD-TEST-001",
            webhook_event_id="BF-EVT-TEST-001",
            amount=Decimal("2122.82"),
            reason="Customer requested refund",
            performed_by="admin@example.com",
            refunded_at=now,
            created_at=now,
        )

        self.payment = SimpleNamespace(
            id=2,
            invoice_id=1,
            payment_reference="BF-PAY-TEST-001",
            status="refunded",
        )

        self.invoice = SimpleNamespace(
            id=1,
            invoice_number="BF-INV-TEST-001",
            customer_id=1,
            customer_name="Test Customer",
            customer_email="customer@example.com",
            subscription_id=6,
            plan_name="Business",
        )

        self.db.execute.return_value.all.return_value = [
            (self.refund, self.payment, self.invoice)
        ]

    def test_refund_history_response(self):

        result = list_refunds(self.db)

        self.assertEqual(len(result), 1)

        refund = result[0]

        self.assertEqual(refund.id, 1)
        self.assertEqual(refund.payment_id, 2)
        self.assertEqual(refund.invoice_id, 1)
        self.assertEqual(refund.customer_id, 1)
        self.assertEqual(refund.subscription_id, 6)
        self.assertEqual(refund.customer_name, "Test Customer")
        self.assertEqual(refund.plan_name, "Business")
        self.assertEqual(refund.amount, Decimal("2122.82"))
        self.assertEqual(refund.currency, "INR")

    def test_refund_transaction_references(self):

        result = list_refunds(self.db)[0]

        self.assertEqual(
            result.refund_reference,
            "BF-RFD-TEST-001",
        )

        self.assertEqual(
            result.payment_reference,
            "BF-PAY-TEST-001",
        )

        self.assertEqual(
            result.request_id,
            "BF-REFUND-TEST-001",
        )

        self.assertEqual(
            result.webhook_event_id,
            "BF-EVT-TEST-001",
        )

    def test_refund_audit_information(self):

        result = list_refunds(self.db)[0]

        self.assertEqual(
            result.reason,
            self.refund.reason,
        )

        self.assertEqual(
            result.performed_by,
            self.refund.performed_by,
        )

        self.assertEqual(
            result.refunded_at,
            self.refund.refunded_at,
        )

        self.assertEqual(
            result.created_at,
            self.refund.created_at,
        )

    def test_empty_refund_history(self):

        self.db.execute.return_value.all.return_value = []

        result = list_refunds(self.db)

        self.assertEqual(result, [])

    def test_default_search_none(self):

        result = list_refunds(
            self.db,
            search=None,
        )

        self.assertEqual(len(result), 1)

    def test_empty_search(self):

        result = list_refunds(
            self.db,
            search="",
        )

        self.assertEqual(len(result), 1)

    def test_whitespace_search(self):

        result = list_refunds(
            self.db,
            search="   ",
        )

        self.assertEqual(len(result), 1)

    def test_valid_search(self):

        result = list_refunds(
            self.db,
            search="Test Customer",
        )

        self.assertEqual(len(result), 1)
        self.db.execute.assert_called_once()

    def test_valid_customer_filter(self):

        result = list_refunds(
            self.db,
            customer_id=1,
        )

        self.assertEqual(len(result), 1)

    def test_valid_invoice_filter(self):

        result = list_refunds(
            self.db,
            invoice_id=1,
        )

        self.assertEqual(len(result), 1)

    def test_valid_date_range(self):

        result = list_refunds(
            self.db,
            from_date=date(2026, 12, 1),
            to_date=date(2026, 12, 10),
        )

        self.assertEqual(len(result), 1)

    def test_valid_pagination(self):

        result = list_refunds(
            self.db,
            skip=0,
            limit=100,
        )

        self.assertEqual(len(result), 1)

    def test_combined_filters(self):

        result = list_refunds(
            self.db,
            search="Test Customer",
            customer_id=1,
            invoice_id=1,
            from_date=date(2026, 12, 1),
            to_date=date(2026, 12, 10),
            skip=0,
            limit=10,
        )

        self.assertEqual(len(result), 1)

    def assert_invalid_filters(self, **parameters):

        with self.assertRaises(HTTPException) as error:

            list_refunds(
                self.db,
                **parameters,
            )

        self.assertEqual(
            error.exception.status_code,
            422,
        )

        self.db.execute.assert_not_called()

    def test_negative_skip(self):

        self.assert_invalid_filters(skip=-1)

    def test_zero_limit(self):

        self.assert_invalid_filters(limit=0)

    def test_excessive_limit(self):

        self.assert_invalid_filters(limit=101)

    def test_invalid_customer_id(self):

        self.assert_invalid_filters(customer_id=0)

    def test_negative_customer_id(self):

        self.assert_invalid_filters(customer_id=-1)

    def test_invalid_invoice_id(self):

        self.assert_invalid_filters(invoice_id=0)

    def test_negative_invoice_id(self):

        self.assert_invalid_filters(invoice_id=-1)

    def test_invalid_date_range(self):

        self.assert_invalid_filters(
            from_date=date(2026, 12, 10),
            to_date=date(2026, 12, 1),
        )

    def test_excessive_search_length(self):

        self.assert_invalid_filters(
            search="A" * 151,
        )

    def test_refund_history_is_read_only(self):

        list_refunds(self.db)

        self.db.add.assert_not_called()
        self.db.delete.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.flush.assert_not_called()


# ============================================================
# REFUND HISTORY API TESTS
# ============================================================

class TestRefundHistoryAPI(unittest.TestCase):

    def setUp(self):

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        self.db = MagicMock()

        self.db.execute.return_value.all.return_value = []

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        self.client = TestClient(app)

        self.admin_user = SimpleNamespace(
            id=1,
            full_name="Test Administrator",
            email="admin@example.com",
            role="admin",
            is_active=True,
        )

        self.regular_user = SimpleNamespace(
            id=2,
            full_name="Test User",
            email="user@example.com",
            role="user",
            is_active=True,
        )

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

    def authenticate_as(self, user):

        app.dependency_overrides[get_current_user] = (
            lambda: user
        )

    def test_admin_can_access_refunds(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get("/refunds")

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        self.assertEqual(response.json(), [])

    def test_regular_user_denied(self):

        self.authenticate_as(self.regular_user)

        response = self.client.get("/refunds")

        self.assertEqual(response.status_code, 403)

        self.db.execute.assert_not_called()

    def test_unauthenticated_user_denied(self):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.get("/refunds")

        self.assertEqual(response.status_code, 401)

        self.db.execute.assert_not_called()

    def test_invalid_token_denied(self):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.get(
            "/refunds",
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_invalid_pagination(self):

        self.authenticate_as(self.admin_user)

        for parameters in (
            {"skip": -1},
            {"limit": 0},
            {"limit": 101},
        ):

            with self.subTest(parameters=parameters):

                response = self.client.get(
                    "/refunds",
                    params=parameters,
                )

                self.assertEqual(
                    response.status_code,
                    422,
                    response.text,
                )

        self.db.execute.assert_not_called()

    def test_invalid_customer_id(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            "/refunds",
            params={"customer_id": 0},
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_invoice_id(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            "/refunds",
            params={"invoice_id": 0},
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_date_range(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            "/refunds",
            params={
                "from_date": "2026-12-10",
                "to_date": "2026-12-01",
            },
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json()["detail"],
            "From date cannot be after to date",
        )

    def test_invalid_search_length(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            "/refunds",
            params={"search": "A" * 151},
        )

        self.assertEqual(response.status_code, 422)

    def test_valid_combined_filters(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            "/refunds",
            params={
                "search": "Test Customer",
                "customer_id": 1,
                "invoice_id": 1,
                "from_date": "2026-12-01",
                "to_date": "2026-12-10",
                "skip": 0,
                "limit": 10,
            },
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        self.assertEqual(response.json(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)