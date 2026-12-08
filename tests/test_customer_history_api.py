import unittest

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user
from app.services import customer_history_service


class TestCustomerHistoryAPI(unittest.TestCase):

    def setUp(self):

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        self.mock_db = MagicMock()

        self.admin_user = SimpleNamespace(
            id=1,
            full_name="Test Administrator",
            email="admin@example.com",
            role="admin",
            is_active=True
        )

        self.regular_user = SimpleNamespace(
            id=2,
            full_name="Test Regular User",
            email="user@example.com",
            role="user",
            is_active=True
        )

        app.dependency_overrides[get_db] = (
            lambda: self.mock_db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.admin_user
        )

        self.client = TestClient(app)

        self.endpoints = [
            "/customers/1/billing-history",
            "/customers/1/activity-summary",
            "/subscriptions/5/history"
        ]

        self.billing_history = {
            "customer_id": 1,
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "company_name": "Test Technologies",
            "total_events": 0,
            "total_subscriptions": 0,
            "total_invoices": 0,
            "total_payments": 0,
            "total_refunds": 0,
            "currency": "INR",
            "events": []
        }

        self.subscription_history = {
            "subscription_id": 5,
            "customer_id": 1,
            "customer_name": "Test Customer",
            "current_plan_id": 5,
            "current_plan_name": "Business",
            "current_status": "active",
            "total_plan_changes": 0,
            "total_events": 0,
            "currency": "INR",
            "plan_changes": [],
            "events": []
        }

        self.activity_summary = {
            "customer_id": 1,
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "company_name": "Test Technologies",

            "total_subscriptions": 0,
            "active_subscriptions": 0,
            "trial_subscriptions": 0,
            "past_due_subscriptions": 0,
            "paused_subscriptions": 0,
            "cancelled_subscriptions": 0,

            "total_invoices": 0,
            "paid_invoices": 0,
            "unpaid_invoices": 0,
            "failed_invoices": 0,
            "draft_invoices": 0,
            "void_invoices": 0,

            "total_payments": 0,
            "successful_payments": 0,
            "failed_payments": 0,
            "pending_payments": 0,
            "refunded_payments": 0,
            "refunds": 0,

            "total_billed": "0.00",
            "total_paid": "0.00",
            "total_refunded": "0.00",
            "net_paid": "0.00",
            "total_outstanding": "0.00",
            "currency": "INR"
        }

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

    # TEST 1: Customer billing history
    @patch.object(
        customer_history_service,
        "get_customer_billing_history"
    )
    def test_customer_billing_history(self, mock_service):

        mock_service.return_value = self.billing_history

        response = self.client.get(
            "/customers/1/billing-history"
        )

        self.assertEqual(
            response.status_code, 200, response.text
        )

        data = response.json()

        self.assertEqual(data["customer_id"], 1)
        self.assertEqual(data["total_events"], 0)
        self.assertEqual(data["events"], [])
        self.assertEqual(data["currency"], "INR")

        mock_service.assert_called_once()

    # TEST 2: Customer activity summary
    @patch.object(
        customer_history_service,
        "get_customer_activity_summary"
    )
    def test_customer_activity_summary(self, mock_service):

        mock_service.return_value = self.activity_summary

        response = self.client.get(
            "/customers/1/activity-summary"
        )

        self.assertEqual(
            response.status_code, 200, response.text
        )

        data = response.json()

        self.assertEqual(data["customer_id"], 1)
        self.assertEqual(data["total_invoices"], 0)
        self.assertEqual(data["total_payments"], 0)
        self.assertEqual(data["refunds"], 0)
        self.assertEqual(data["currency"], "INR")

        mock_service.assert_called_once()

    # TEST 3: Subscription history
    @patch.object(
        customer_history_service,
        "get_subscription_history"
    )
    def test_subscription_history(self, mock_service):

        mock_service.return_value = (
            self.subscription_history
        )

        response = self.client.get(
            "/subscriptions/5/history"
        )

        self.assertEqual(
            response.status_code, 200, response.text
        )

        data = response.json()

        self.assertEqual(data["subscription_id"], 5)
        self.assertEqual(data["current_plan_name"], "Business")
        self.assertEqual(data["current_status"], "active")
        self.assertEqual(data["plan_changes"], [])
        self.assertEqual(data["events"], [])

        mock_service.assert_called_once()

    # TEST 4: Billing history customer not found
    @patch.object(
        customer_history_service,
        "get_customer_billing_history"
    )
    def test_billing_history_not_found(self, mock_service):

        mock_service.side_effect = HTTPException(
            status_code=404,
            detail="Customer not found"
        )

        response = self.client.get(
            "/customers/999999/billing-history"
        )

        self.assertEqual(response.status_code, 404)

    # TEST 5: Activity summary customer not found
    @patch.object(
        customer_history_service,
        "get_customer_activity_summary"
    )
    def test_activity_summary_not_found(self, mock_service):

        mock_service.side_effect = HTTPException(
            status_code=404,
            detail="Customer not found"
        )

        response = self.client.get(
            "/customers/999999/activity-summary"
        )

        self.assertEqual(response.status_code, 404)

    # TEST 6: Subscription not found
    @patch.object(
        customer_history_service,
        "get_subscription_history"
    )
    def test_subscription_not_found(self, mock_service):

        mock_service.side_effect = HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

        response = self.client.get(
            "/subscriptions/999999/history"
        )

        self.assertEqual(response.status_code, 404)

    # TEST 7: Invalid billing history customer ID
    def test_invalid_billing_history_id(self):

        for customer_id in [0, -1, "invalid"]:

            with self.subTest(customer_id=customer_id):

                response = self.client.get(
                    f"/customers/{customer_id}/billing-history"
                )

                self.assertEqual(
                    response.status_code, 422
                )

    # TEST 8: Invalid activity summary customer ID
    def test_invalid_activity_summary_id(self):

        for customer_id in [0, -1, "invalid"]:

            with self.subTest(customer_id=customer_id):

                response = self.client.get(
                    f"/customers/{customer_id}/activity-summary"
                )

                self.assertEqual(
                    response.status_code, 422
                )

    # TEST 9: Invalid subscription ID
    def test_invalid_subscription_id(self):

        for subscription_id in [0, -1, "invalid"]:

            with self.subTest(
                subscription_id=subscription_id
            ):

                response = self.client.get(
                    f"/subscriptions/{subscription_id}/history"
                )

                self.assertEqual(
                    response.status_code, 422
                )

    # TEST 10: Unauthenticated access
    def test_unauthenticated_access(self):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        for endpoint in self.endpoints:

            with self.subTest(endpoint=endpoint):

                response = self.client.get(endpoint)

                self.assertEqual(
                    response.status_code,
                    401,
                    response.text
                )

    # TEST 11: Regular-user access
    def test_regular_user_access(self):

        app.dependency_overrides[get_current_user] = (
            lambda: self.regular_user
        )

        for endpoint in self.endpoints:

            with self.subTest(endpoint=endpoint):

                response = self.client.get(endpoint)

                self.assertEqual(
                    response.status_code,
                    403,
                    response.text
                )

    # TEST 12: Customer 360 frontend route
    def test_customer_history_page(self):

        response = self.client.get(
            "/home/customer-history"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "customer_history.js",
            response.text
        )

        self.assertIn(
            "customer_history.css",
            response.text
        )

    # TEST 13: Audit Log Viewer frontend route
    def test_audit_log_page(self):

        response = self.client.get(
            "/home/audit-logs"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "audit_logs.js",
            response.text
        )

        self.assertIn(
            "audit_logs.css",
            response.text
        )


if __name__ == "__main__":
    unittest.main()