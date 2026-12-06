import unittest
from decimal import Decimal
from datetime import date
from app.services.proration_service import calculate_billing_days
from app.services.proration_service import (
    calculate_proration,
    round_money,
    determine_adjustment_type,
)

from app.schemas import ProrationAdjustmentType


class TestProrationCalculation(unittest.TestCase):
    """Unit tests for the BillFlow proration engine."""

    def test_upgrade_half_cycle(self):
        result = calculate_proration(
            Decimal("1000.00"),
            Decimal("2000.00"),
            30,
            15,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("500.00")
        )
        self.assertEqual(
            result["charge_amount"], Decimal("1000.00")
        )
        self.assertEqual(
            result["net_amount"], Decimal("500.00")
        )
        self.assertEqual(
            result["amount_due"], Decimal("500.00")
        )
        self.assertEqual(
            result["customer_credit"], Decimal("0.00")
        )

    def test_downgrade_half_cycle(self):
        result = calculate_proration(
            Decimal("2000.00"),
            Decimal("1000.00"),
            30,
            15,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("1000.00")
        )
        self.assertEqual(
            result["charge_amount"], Decimal("500.00")
        )
        self.assertEqual(
            result["net_amount"], Decimal("-500.00")
        )
        self.assertEqual(
            result["amount_due"], Decimal("0.00")
        )
        self.assertEqual(
            result["customer_credit"], Decimal("500.00")
        )

    def test_equal_price_plan_change(self):
        result = calculate_proration(
            Decimal("1000.00"),
            Decimal("1000.00"),
            30,
            15,
        )

        self.assertEqual(
            result["net_amount"], Decimal("0.00")
        )
        self.assertEqual(
            result["adjustment_type"],
            ProrationAdjustmentType.LATERAL,
        )

    def test_full_cycle_upgrade(self):
        result = calculate_proration(
            Decimal("1199.00"),
            Decimal("1799.00"),
            31,
            31,
        )

        self.assertEqual(
            result["net_amount"], Decimal("600.00")
        )

    def test_full_cycle_downgrade(self):
        result = calculate_proration(
            Decimal("1799.00"),
            Decimal("1199.00"),
            31,
            31,
        )

        self.assertEqual(
            result["net_amount"], Decimal("-600.00")
        )

    def test_billflow_monthly_downgrade(self):
        result = calculate_proration(
            Decimal("1799.00"),
            Decimal("1199.00"),
            31,
            30,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("1740.97")
        )
        self.assertEqual(
            result["charge_amount"], Decimal("1160.32")
        )
        self.assertEqual(
            result["net_amount"], Decimal("-580.65")
        )

    def test_billflow_monthly_upgrade(self):
        result = calculate_proration(
            Decimal("1199.00"),
            Decimal("1799.00"),
            31,
            30,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("1160.32")
        )
        self.assertEqual(
            result["charge_amount"], Decimal("1740.97")
        )
        self.assertEqual(
            result["net_amount"], Decimal("580.65")
        )

    def test_zero_remaining_days(self):
        result = calculate_proration(
            Decimal("1000.00"),
            Decimal("2000.00"),
            30,
            0,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("0.00")
        )
        self.assertEqual(
            result["charge_amount"], Decimal("0.00")
        )
        self.assertEqual(
            result["net_amount"], Decimal("0.00")
        )

    def test_upgrade_from_free_plan(self):
        result = calculate_proration(
            Decimal("0.00"),
            Decimal("1000.00"),
            30,
            15,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("0.00")
        )
        self.assertEqual(
            result["net_amount"], Decimal("500.00")
        )

    def test_downgrade_to_free_plan(self):
        result = calculate_proration(
            Decimal("1000.00"),
            Decimal("0.00"),
            30,
            15,
        )

        self.assertEqual(
            result["customer_credit"], Decimal("500.00")
        )

    def test_annual_plan_proration(self):
        result = calculate_proration(
            Decimal("12000.00"),
            Decimal("24000.00"),
            365,
            100,
        )

        self.assertEqual(
            result["credit_amount"], Decimal("3287.67")
        )
        self.assertEqual(
            result["charge_amount"], Decimal("6575.34")
        )
        self.assertEqual(
            result["net_amount"], Decimal("3287.67")
        )

    def test_negative_old_plan_price(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("-100.00"),
                Decimal("200.00"),
                30,
                15,
            )

    def test_negative_new_plan_price(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("100.00"),
                Decimal("-200.00"),
                30,
                15,
            )

    def test_zero_total_days(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("100.00"),
                Decimal("200.00"),
                0,
                0,
            )

    def test_negative_total_days(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("100.00"),
                Decimal("200.00"),
                -30,
                0,
            )

    def test_negative_remaining_days(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("100.00"),
                Decimal("200.00"),
                30,
                -1,
            )

    def test_remaining_days_exceed_total(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("100.00"),
                Decimal("200.00"),
                30,
                31,
            )

    def test_non_finite_price(self):
        with self.assertRaises(ValueError):
            calculate_proration(
                Decimal("Infinity"),
                Decimal("200.00"),
                30,
                15,
            )

    def test_money_rounding_up(self):
        self.assertEqual(
            round_money(Decimal("100.125")),
            Decimal("100.13"),
        )

    def test_money_rounding_down(self):
        self.assertEqual(
            round_money(Decimal("100.124")),
            Decimal("100.12"),
        )

    def test_negative_money_rounding(self):
        self.assertEqual(
            round_money(Decimal("-100.125")),
            Decimal("-100.13"),
        )

    def test_upgrade_adjustment_type(self):
        self.assertEqual(
            determine_adjustment_type(
                Decimal("100.00"),
                Decimal("200.00"),
            ),
            ProrationAdjustmentType.UPGRADE,
        )

    def test_downgrade_adjustment_type(self):
        self.assertEqual(
            determine_adjustment_type(
                Decimal("200.00"),
                Decimal("100.00"),
            ),
            ProrationAdjustmentType.DOWNGRADE,
        )

    def test_lateral_adjustment_type(self):
        self.assertEqual(
            determine_adjustment_type(
                Decimal("100.00"),
                Decimal("100.00"),
            ),
            ProrationAdjustmentType.LATERAL,
        )
class TestProrationBillingDays(unittest.TestCase):
    """Tests for proration billing cycle date calculations."""

    def test_monthly_31_day_cycle(self):
        result = calculate_billing_days(
            date(2026, 12, 5),
            date(2027, 1, 5),
            date(2026, 12, 6),
        )

        self.assertEqual(result, (31, 30))

    def test_monthly_30_day_cycle(self):
        result = calculate_billing_days(
            date(2026, 6, 1),
            date(2026, 7, 1),
            date(2026, 6, 16),
        )

        self.assertEqual(result, (30, 15))

    def test_february_non_leap_year(self):
        result = calculate_billing_days(
            date(2026, 2, 1),
            date(2026, 3, 1),
            date(2026, 2, 15),
        )

        self.assertEqual(result, (28, 14))

    def test_february_leap_year(self):
        result = calculate_billing_days(
            date(2028, 2, 1),
            date(2028, 3, 1),
            date(2028, 2, 15),
        )

        self.assertEqual(result, (29, 15))

    def test_annual_billing_cycle(self):
        result = calculate_billing_days(
            date(2026, 12, 5),
            date(2027, 12, 5),
            date(2026, 12, 6),
        )

        self.assertEqual(result, (365, 364))

    def test_annual_leap_year_cycle(self):
        result = calculate_billing_days(
            date(2028, 1, 1),
            date(2029, 1, 1),
            date(2028, 1, 2),
        )

        self.assertEqual(result, (366, 365))

    def test_first_day_of_cycle(self):
        result = calculate_billing_days(
            date(2026, 12, 5),
            date(2027, 1, 5),
            date(2026, 12, 5),
        )

        self.assertEqual(result, (31, 31))

    def test_last_day_of_cycle(self):
        result = calculate_billing_days(
            date(2026, 12, 5),
            date(2027, 1, 5),
            date(2027, 1, 4),
        )

        self.assertEqual(result, (31, 1))

    def test_effective_date_before_cycle(self):
        with self.assertRaises(ValueError):
            calculate_billing_days(
                date(2026, 12, 5),
                date(2027, 1, 5),
                date(2026, 12, 4),
            )

    def test_effective_date_on_renewal(self):
        with self.assertRaises(ValueError):
            calculate_billing_days(
                date(2026, 12, 5),
                date(2027, 1, 5),
                date(2027, 1, 5),
            )

    def test_effective_date_after_renewal(self):
        with self.assertRaises(ValueError):
            calculate_billing_days(
                date(2026, 12, 5),
                date(2027, 1, 5),
                date(2027, 1, 6),
            )

    def test_zero_length_billing_cycle(self):
        with self.assertRaises(ValueError):
            calculate_billing_days(
                date(2026, 12, 5),
                date(2026, 12, 5),
                date(2026, 12, 5),
            )

    def test_invalid_billing_cycle_order(self):
        with self.assertRaises(ValueError):
            calculate_billing_days(
                date(2027, 1, 5),
                date(2026, 12, 5),
                date(2027, 1, 5),
            )

if __name__ == "__main__":
    unittest.main()