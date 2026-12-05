import unittest
from datetime import date

from app.services.billing_service import (
    calculate_renewal_date
)


class TestBillingService(unittest.TestCase):

    def test_monthly_renewal(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2026, 12, 5), "monthly"
            ),
            date(2027, 1, 5)
        )

    def test_yearly_renewal(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2026, 12, 5), "yearly"
            ),
            date(2027, 12, 5)
        )

    def test_month_end_non_leap_year(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2027, 1, 31), "monthly"
            ),
            date(2027, 2, 28)
        )

    def test_month_end_leap_year(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2028, 1, 31), "monthly"
            ),
            date(2028, 2, 29)
        )

    def test_yearly_leap_day(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2028, 2, 29), "yearly"
            ),
            date(2029, 2, 28)
        )

    def test_original_billing_day_preserved(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2027, 1, 31), "monthly", 2
            ),
            date(2027, 3, 31)
        )

    def test_multiple_monthly_cycles(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2026, 12, 5), "monthly", 6
            ),
            date(2027, 6, 5)
        )

    def test_multiple_yearly_cycles(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2026, 12, 5), "yearly", 3
            ),
            date(2029, 12, 5)
        )

    def test_invalid_billing_interval(self):
        with self.assertRaises(ValueError):
            calculate_renewal_date(
                date(2026, 12, 5), "weekly"
            )

    def test_zero_cycle_number(self):
        with self.assertRaises(ValueError):
            calculate_renewal_date(
                date(2026, 12, 5), "monthly", 0
            )

    def test_negative_cycle_number(self):
        with self.assertRaises(ValueError):
            calculate_renewal_date(
                date(2026, 12, 5), "monthly", -1
            )

    def test_leap_day_restoration(self):
        self.assertEqual(
            calculate_renewal_date(
                date(2028, 2, 29), "yearly", 4
            ),
            date(2032, 2, 29)
        )


if __name__ == "__main__":
    unittest.main()