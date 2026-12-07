
import unittest

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services.dashboard_service import (
    round_decimal,
    calculate_percentage,
    get_subscription_counts,
    get_trial_conversion,
    get_monthly_recurring_revenue,
    get_revenue_by_plan,
    get_subscription_metrics,
    get_financial_metrics,
    get_dashboard_summary,
)


class TestDashboardService(unittest.TestCase):

    def setUp(self):
        self.db = MagicMock()

    def test_decimal_rounding(self):
        self.assertEqual(
            round_decimal("123.456"),
            Decimal("123.46"),
        )

    def test_decimal_half_up(self):
        self.assertEqual(
            round_decimal("10.005"),
            Decimal("10.01"),
        )

    def test_decimal_none(self):
        self.assertEqual(
            round_decimal(None),
            Decimal("0.00"),
        )

    def test_percentage(self):
        self.assertEqual(
            calculate_percentage(4, 7),
            Decimal("57.14"),
        )

    def test_percentage_zero_denominator(self):
        self.assertEqual(
            calculate_percentage(0, 0),
            Decimal("0.00"),
        )

    def test_percentage_full_conversion(self):
        self.assertEqual(
            calculate_percentage(5, 5),
            Decimal("100.00"),
        )

    def test_subscription_counts(self):

        self.db.execute.return_value.all.return_value = [
            ("active", 2),
            ("cancelled", 4),
            ("past_due", 1),
        ]

        result = get_subscription_counts(self.db)

        self.assertEqual(result["active"], 2)
        self.assertEqual(result["cancelled"], 4)
        self.assertEqual(result["past_due"], 1)
        self.assertEqual(result["trial"], 0)
        self.assertEqual(result["paused"], 0)

    def test_empty_subscription_counts(self):

        self.db.execute.return_value.all.return_value = []

        result = get_subscription_counts(self.db)

        self.assertEqual(sum(result.values()), 0)

    def test_monthly_recurring_revenue(self):

        self.db.scalar.return_value = Decimal("3882.25")

        result = get_monthly_recurring_revenue(self.db)

        self.assertEqual(result, Decimal("3882.25"))

    def test_zero_recurring_revenue(self):

        self.db.scalar.return_value = None

        result = get_monthly_recurring_revenue(self.db)

        self.assertEqual(result, Decimal("0.00"))

    def test_revenue_by_plan(self):

        self.db.execute.return_value.all.return_value = [
            SimpleNamespace(
                plan_id=6,
                plan="Enterprise Annual",
                billing_interval="yearly",
                active_subscriptions=1,
                revenue=Decimal("2083.25"),
            ),
            SimpleNamespace(
                plan_id=5,
                plan="Business",
                billing_interval="monthly",
                active_subscriptions=1,
                revenue=Decimal("1799.00"),
            ),
        ]

        result = get_revenue_by_plan(self.db)

        self.assertEqual(len(result), 2)

        self.assertEqual(
            result[0].revenue,
            Decimal("2083.25"),
        )

        self.assertEqual(
            result[1].revenue,
            Decimal("1799.00"),
        )

    def test_empty_revenue_by_plan(self):

        self.db.execute.return_value.all.return_value = []

        self.assertEqual(
            get_revenue_by_plan(self.db),
            [],
        )

    def test_trial_conversion(self):

        subscriptions = [
            SimpleNamespace(
                id=1,
                status="active",
                trial_end_date=None,
            ),
            SimpleNamespace(
                id=2,
                status="trial",
                trial_end_date=None,
            ),
        ]

        logs = [
            SimpleNamespace(
                entity_id=1,
                old_value={"status": "trial"},
                new_value={"status": "active"},
            ),
        ]

        self.db.execute.return_value.all.side_effect = [
            subscriptions,
            logs,
        ]

        result = get_trial_conversion(self.db)

        self.assertEqual(result["total_trials"], 2)

        self.assertEqual(result["converted_trials"], 1)

        self.assertEqual(
            result["trial_conversion_rate"],
            Decimal("50.00"),
        )

    def test_no_trial_history(self):

        self.db.execute.return_value.all.side_effect = [
            [],
            [],
        ]

        result = get_trial_conversion(self.db)

        self.assertEqual(result["total_trials"], 0)

        self.assertEqual(result["converted_trials"], 0)

        self.assertIsNone(
            result["trial_conversion_rate"]
        )

    @patch(
        "app.services.dashboard_service.get_trial_conversion"
    )
    @patch(
        "app.services.dashboard_service.get_subscription_counts"
    )
    def test_subscription_metrics(
        self,
        mock_counts,
        mock_trials,
    ):

        mock_counts.return_value = {
            "active": 2,
            "trial": 0,
            "past_due": 1,
            "paused": 0,
            "cancelled": 4,
        }

        mock_trials.return_value = {
            "total_trials": 2,
            "converted_trials": 1,
            "trial_conversion_rate": Decimal("50.00"),
        }

        result = get_subscription_metrics(self.db)

        self.assertEqual(result.total, 7)

        self.assertEqual(result.active, 2)

        self.assertEqual(
            result.churn_rate,
            Decimal("57.14"),
        )

    def test_financial_metrics(self):

        self.db.execute.return_value.one.return_value = (
            SimpleNamespace(
                total_collected=Decimal("2122.82"),
                total_refunded=Decimal("2122.82"),
            )
        )

        self.db.scalar.return_value = Decimal("33744.46")

        result = get_financial_metrics(self.db)

        self.assertEqual(
            result["total_collected"],
            Decimal("2122.82"),
        )

        self.assertEqual(
            result["total_refunded"],
            Decimal("2122.82"),
        )

        self.assertEqual(
            result["net_collected"],
            Decimal("0.00"),
        )

        self.assertEqual(
            result["outstanding_amount"],
            Decimal("33744.46"),
        )

    @patch(
        "app.services.dashboard_service.get_financial_metrics"
    )
    @patch(
        "app.services.dashboard_service.get_monthly_recurring_revenue"
    )
    @patch(
        "app.services.dashboard_service.get_subscription_metrics"
    )
    def test_dashboard_summary(
        self,
        mock_metrics,
        mock_mrr,
        mock_financial,
    ):

        self.db.scalar.side_effect = [4, 4]

        mock_metrics.return_value = SimpleNamespace(
            total=7,
            active=2,
            cancelled=4,
            churn_rate=Decimal("57.14"),
            trial_conversion_rate=Decimal("50.00"),
            total_trials=2,
            converted_trials=1,
        )

        mock_mrr.return_value = Decimal("3882.25")

        mock_financial.return_value = {
            "total_collected": Decimal("2122.82"),
            "total_refunded": Decimal("2122.82"),
            "net_collected": Decimal("0.00"),
            "outstanding_amount": Decimal("33744.46"),
        }

        result = get_dashboard_summary(self.db)

        self.assertEqual(result.total_customers, 4)

        self.assertEqual(result.total_plans, 4)

        self.assertEqual(result.total_subscriptions, 7)

        self.assertEqual(
            result.mrr,
            Decimal("3882.25"),
        )

        self.assertEqual(
            result.arr,
            Decimal("46587.00"),
        )

        self.assertEqual(result.currency, "INR")


if __name__ == "__main__":
    unittest.main()
