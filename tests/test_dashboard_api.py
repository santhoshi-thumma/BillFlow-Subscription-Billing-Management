
import unittest

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user


class TestDashboardAPI(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: SimpleNamespace(
                id=1,
                email="admin@example.com",
                full_name="Test Admin",
                is_active=True,
                role="admin",
            )
        )

        self.client = TestClient(app)

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

    @patch(
        "app.routers.dashboard.get_dashboard_summary"
    )
    def test_dashboard_summary(self, mock_summary):

        mock_summary.return_value = {
            "total_customers": 4,
            "total_subscriptions": 7,
            "active_subscriptions": 2,
            "cancelled_subscriptions": 4,
            "total_plans": 4,
            "mrr": "3882.25",
            "arr": "46587.00",
            "churn_rate": "57.14",
            "trial_conversion_rate": "50.00",
            "total_trials": 2,
            "converted_trials": 1,
            "total_collected": "2122.82",
            "total_refunded": "2122.82",
            "net_collected": "0.00",
            "outstanding_amount": "33744.46",
            "currency": "INR",
        }

        response = self.client.get(
            "/dashboard/summary"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["total_customers"],
            4,
        )

        self.assertEqual(
            response.json()["mrr"],
            "3882.25",
        )

    @patch(
        "app.routers.dashboard.get_revenue_by_plan"
    )
    def test_revenue_by_plan(self, mock_revenue):

        mock_revenue.return_value = [
            {
                "plan_id": 6,
                "plan": "Enterprise Annual",
                "billing_interval": "yearly",
                "active_subscriptions": 1,
                "revenue": "2083.25",
                "currency": "INR",
            }
        ]

        response = self.client.get(
            "/dashboard/revenue-by-plan"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.json()), 1)

    @patch(
        "app.routers.dashboard.get_revenue_by_plan"
    )
    def test_empty_revenue(self, mock_revenue):

        mock_revenue.return_value = []

        response = self.client.get(
            "/dashboard/revenue-by-plan"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json(), [])

    @patch(
        "app.routers.dashboard.get_subscription_metrics"
    )
    def test_subscription_metrics(self, mock_metrics):

        mock_metrics.return_value = {
            "total": 7,
            "active": 2,
            "trial": 0,
            "past_due": 1,
            "paused": 0,
            "cancelled": 4,
            "churn_rate": "57.14",
            "trial_conversion_rate": None,
            "total_trials": 0,
            "converted_trials": 0,
        }

        response = self.client.get(
            "/dashboard/subscription-metrics"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json()["total"], 7)

        self.assertIsNone(
            response.json()["trial_conversion_rate"]
        )

    @patch(
        "app.routers.dashboard.get_recent_activity"
    )
    def test_recent_activity(self, mock_activity):

        mock_activity.return_value = [
            {
                "id": 1,
                "entity_type": "payment",
                "entity_id": 2,
                "action": "refund_completed",
                "performed_by": "admin@example.com",
                "created_at": datetime.now(timezone.utc),
            }
        ]

        response = self.client.get(
            "/dashboard/recent-activity?limit=10"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.json()), 1)

        mock_activity.assert_called_once_with(
            db=self.db,
            limit=10,
        )

    def test_invalid_activity_limit_zero(self):

        response = self.client.get(
            "/dashboard/recent-activity?limit=0"
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_activity_limit_above_maximum(self):

        response = self.client.get(
            "/dashboard/recent-activity?limit=51"
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_activity_limit_negative(self):

        response = self.client.get(
            "/dashboard/recent-activity?limit=-1"
        )

        self.assertEqual(response.status_code, 422)

    def test_dashboard_authentication_required(self):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        endpoints = [
            "/dashboard/summary",
            "/dashboard/revenue-by-plan",
            "/dashboard/subscription-metrics",
            "/dashboard/recent-activity",
        ]

        for endpoint in endpoints:

            with self.subTest(endpoint=endpoint):

                response = self.client.get(endpoint)

                self.assertEqual(
                    response.status_code,
                    401,
                )


if __name__ == "__main__":
    unittest.main()
