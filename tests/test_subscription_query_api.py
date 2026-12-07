"""
BillFlow Subscription Retrieval and Security Tests.

Milestone 2 - Task 2

Tests subscription listing, details, search, pagination,
authentication and proration confirmation validation.
"""

import unittest

from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user


class TestSubscriptionQueryAPI(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        self.user = SimpleNamespace(
            id=1,
            email="test@example.com",
            full_name="Test Administrator",
            is_active=True,
            role="admin",
        )

        self.previous_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.client = TestClient(app)

        self.subscription = {
            "id": 5,
            "customer_id": 1,
            "plan_id": 5,
            "status": "active",
            "start_date": date(2026, 12, 5),
            "end_date": None,
            "trial_end_date": None,
            "status_changed_at": datetime.now(timezone.utc),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

        self.details = {
            **self.subscription,

            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "company_name": "Test Technologies",

            "plan_name": "Business",
            "plan_price": Decimal("1799.00"),
            "billing_interval": "monthly",
            "plan_archived": False,

            "billing_cycle": {
                "billing_cycle_id": 3,
                "cycle_start_date": date(2026, 12, 5),
                "cycle_end_date": date(2027, 1, 4),
                "renewal_date": date(2027, 1, 5),
                "total_days": 31,
                "remaining_days": 30,
                "status": "pending",
            },
        }

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )

    # ==========================================
    # SUBSCRIPTION LISTING
    # ==========================================

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_list_subscriptions(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get("/subscriptions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["id"], 5)

        mock_list.assert_called_once_with(
            db=self.db,
            search=None,
            status=None,
            customer_id=None,
            plan_id=None,
            skip=0,
            limit=50,
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_empty_subscription_list(self, mock_list):

        mock_list.return_value = []

        response = self.client.get("/subscriptions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_search_by_customer(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={"search": "Test Customer"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["search"],
            "Test Customer",
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_search_by_plan(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={"search": "Business"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["search"],
            "Business",
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_search_by_subscription_id(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={"search": "5"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["search"],
            "5",
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_filter_by_status(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={"status": "active"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["status"],
            "active",
        )

    def test_invalid_status(self):

        response = self.client.get(
            "/subscriptions",
            params={"status": "unknown"},
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json()["detail"],
            "Invalid subscription status",
        )

        self.db.scalars.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_filter_by_customer_id(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={"customer_id": 1},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["customer_id"],
            1,
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_filter_by_plan_id(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={"plan_id": 5},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["plan_id"],
            5,
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_combined_filters(self, mock_list):

        mock_list.return_value = [self.subscription]

        response = self.client.get(
            "/subscriptions",
            params={
                "search": "Business",
                "status": "active",
                "customer_id": 1,
                "plan_id": 5,
                "skip": 0,
                "limit": 10,
            },
        )

        self.assertEqual(response.status_code, 200)

        mock_list.assert_called_once_with(
            db=self.db,
            search="Business",
            status="active",
            customer_id=1,
            plan_id=5,
            skip=0,
            limit=10,
        )

    # ==========================================
    # PAGINATION AND REQUEST VALIDATION
    # ==========================================

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_pagination(self, mock_list):

        mock_list.return_value = []

        response = self.client.get(
            "/subscriptions",
            params={
                "skip": 10,
                "limit": 5,
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["skip"], 10
        )

        self.assertEqual(
            mock_list.call_args.kwargs["limit"], 5
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_maximum_pagination_limit(self, mock_list):

        mock_list.return_value = []

        response = self.client.get(
            "/subscriptions",
            params={"limit": 100},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["limit"], 100
        )

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_excessive_pagination_limit(self, mock_list):

        response = self.client.get(
            "/subscriptions",
            params={"limit": 101},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_zero_pagination_limit(self, mock_list):

        response = self.client.get(
            "/subscriptions",
            params={"limit": 0},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_negative_offset(self, mock_list):

        response = self.client.get(
            "/subscriptions",
            params={"skip": -1},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_invalid_customer_id(self, mock_list):

        response = self.client.get(
            "/subscriptions",
            params={"customer_id": 0},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_invalid_plan_id(self, mock_list):

        response = self.client.get(
            "/subscriptions",
            params={"plan_id": -1},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_excessive_search_length(self, mock_list):

        response = self.client.get(
            "/subscriptions",
            params={"search": "a" * 101},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    # ==========================================
    # SUBSCRIPTION DETAILS
    # ==========================================

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_get_subscription_details(self, mock_details):

        mock_details.return_value = self.details

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], 5)
        self.assertEqual(data["status"], "active")

        self.assertEqual(
            data["customer_name"], "Test Customer"
        )

        self.assertEqual(data["plan_name"], "Business")

        mock_details.assert_called_once_with(
            db=self.db,
            subscription_id=5,
        )

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_subscription_financial_details(
        self, mock_details
    ):

        mock_details.return_value = self.details

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            Decimal(str(data["plan_price"])),
            Decimal("1799.00"),
        )

        self.assertEqual(
            data["billing_interval"], "monthly"
        )

        self.assertFalse(data["plan_archived"])

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_subscription_billing_cycle(
        self, mock_details
    ):

        mock_details.return_value = self.details

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 200)

        cycle = response.json()["billing_cycle"]

        self.assertEqual(cycle["billing_cycle_id"], 3)
        self.assertEqual(cycle["total_days"], 31)
        self.assertEqual(cycle["remaining_days"], 30)
        self.assertEqual(cycle["renewal_date"], "2027-01-05")
        self.assertEqual(cycle["status"], "pending")

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_subscription_without_billing_cycle(
        self, mock_details
    ):

        details = self.details.copy()
        details["billing_cycle"] = None

        mock_details.return_value = details

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(
            response.json()["billing_cycle"]
        )

    def test_subscription_not_found(self):

        self.db.get.return_value = None

        response = self.client.get(
            "/subscriptions/99999"
        )

        self.assertEqual(response.status_code, 404)

        self.assertEqual(
            response.json()["detail"],
            "Subscription not found",
        )

    def test_subscription_customer_not_found(self):

        subscription = SimpleNamespace(
            **self.subscription
        )

        self.db.get.side_effect = [
            subscription,
            None,
        ]

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 404)

        self.assertEqual(
            response.json()["detail"],
            "Subscription customer not found",
        )

    def test_subscription_plan_not_found(self):

        subscription = SimpleNamespace(
            **self.subscription
        )

        customer = SimpleNamespace(id=1)

        self.db.get.side_effect = [
            subscription,
            customer,
            None,
        ]

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 404)

        self.assertEqual(
            response.json()["detail"],
            "Subscription plan not found",
        )

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_zero_subscription_id(self, mock_details):

        response = self.client.get("/subscriptions/0")

        self.assertEqual(response.status_code, 422)
        mock_details.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_negative_subscription_id(self, mock_details):

        response = self.client.get("/subscriptions/-1")

        self.assertEqual(response.status_code, 422)
        mock_details.assert_not_called()

    # ==========================================
    # READ-ONLY ROUTER BEHAVIOUR
    # ==========================================

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_subscription_listing_is_read_only(
        self, mock_list
    ):

        mock_list.return_value = [self.subscription]

        response = self.client.get("/subscriptions")

        self.assertEqual(response.status_code, 200)

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.flush.assert_not_called()
        self.db.delete.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_subscription_details_are_read_only(
        self, mock_details
    ):

        mock_details.return_value = self.details

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 200)

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.flush.assert_not_called()
        self.db.delete.assert_not_called()

    # ==========================================
    # AUTHENTICATION SECURITY
    # ==========================================

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_unauthorized_subscription_list(
        self, mock_list
    ):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get("/subscriptions")

        self.assertEqual(response.status_code, 401)
        mock_list.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_subscription_details"
    )
    def test_unauthorized_subscription_details(
        self, mock_details
    ):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get("/subscriptions/5")

        self.assertEqual(response.status_code, 401)
        mock_details.assert_not_called()

    @patch(
        "app.routers.subscriptions.list_subscriptions"
    )
    def test_invalid_authentication_token(self, mock_list):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get(
            "/subscriptions",
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)
        mock_list.assert_not_called()


# ============================================================
# PRORATION CONFIRMATION SECURITY
# ============================================================

class TestProrationConfirmationSecurity(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        self.user = SimpleNamespace(
            id=1,
            email="test@example.com",
            full_name="Test Administrator",
            is_active=True,
            role="admin",
        )

        self.previous_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.client = TestClient(app)

        self.url = "/subscriptions/5/change-plan"

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_only_expected_old_plan_id(self, mock_change):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 2,
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_only_expected_net_amount(self, mock_change):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_net_amount": "580.65",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_only_expected_effective_date(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_missing_expected_old_plan_id(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_net_amount": "580.65",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_missing_expected_net_amount(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 2,
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_missing_expected_effective_date(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 2,
                "expected_net_amount": "580.65",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_invalid_expected_old_plan_id(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 0,
                "expected_net_amount": "580.65",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_invalid_net_amount_precision(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 2,
                "expected_net_amount": "580.651",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_excessive_net_amount_digits(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 2,
                "expected_net_amount": "10000000000.01",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_invalid_confirmation_date(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "expected_old_plan_id": 2,
                "expected_net_amount": "580.65",
                "expected_effective_date": "2026-02-30",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()


if __name__ == "__main__":
    unittest.main()