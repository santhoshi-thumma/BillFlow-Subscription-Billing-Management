
"""
BillFlow Invoice Service Tests.

Tests financial calculations, invoice identification,
duplicate prevention and invoice retrieval.
"""

import unittest
import re

from decimal import Decimal
from datetime import date
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.services.invoice_service import (
    calculate_invoice_amounts,
    generate_invoice_number,
    generate_invoice,
    get_invoice
)


class TestInvoiceCalculations(unittest.TestCase):

    # ==========================================
    # FINANCIAL CALCULATIONS
    # ==========================================

    def test_monthly_invoice_calculation(self):

        result = calculate_invoice_amounts(
            Decimal("1799.00"),
            Decimal("18.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("1799.00"),
                Decimal("323.82"),
                Decimal("2122.82")
            )
        )


    def test_yearly_invoice_calculation(self):

        result = calculate_invoice_amounts(
            Decimal("24999.00"),
            Decimal("18.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("24999.00"),
                Decimal("4499.82"),
                Decimal("29498.82")
            )
        )


    def test_zero_tax(self):

        result = calculate_invoice_amounts(
            Decimal("1000.00"),
            Decimal("0.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("1000.00"),
                Decimal("0.00"),
                Decimal("1000.00")
            )
        )


    def test_zero_price(self):

        result = calculate_invoice_amounts(
            Decimal("0.00"),
            Decimal("18.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("0.00"),
                Decimal("0.00"),
                Decimal("0.00")
            )
        )


    def test_fractional_tax_rate(self):

        result = calculate_invoice_amounts(
            Decimal("1000.00"),
            Decimal("12.50")
        )

        self.assertEqual(
            result,
            (
                Decimal("1000.00"),
                Decimal("125.00"),
                Decimal("1125.00")
            )
        )


    def test_decimal_rounding(self):

        result = calculate_invoice_amounts(
            Decimal("99.99"),
            Decimal("18.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("99.99"),
                Decimal("18.00"),
                Decimal("117.99")
            )
        )


    def test_half_up_rounding(self):

        result = calculate_invoice_amounts(
            Decimal("0.05"),
            Decimal("10.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("0.05"),
                Decimal("0.01"),
                Decimal("0.06")
            )
        )


    def test_maximum_tax_rate(self):

        result = calculate_invoice_amounts(
            Decimal("500.00"),
            Decimal("100.00")
        )

        self.assertEqual(
            result,
            (
                Decimal("500.00"),
                Decimal("500.00"),
                Decimal("1000.00")
            )
        )


    # ==========================================
    # INVALID FINANCIAL VALUES
    # ==========================================

    def test_negative_price(self):

        with self.assertRaises(ValueError):

            calculate_invoice_amounts(
                Decimal("-100.00"),
                Decimal("18.00")
            )


    def test_negative_tax_rate(self):

        with self.assertRaises(ValueError):

            calculate_invoice_amounts(
                Decimal("1000.00"),
                Decimal("-5.00")
            )


    def test_tax_rate_above_limit(self):

        with self.assertRaises(ValueError):

            calculate_invoice_amounts(
                Decimal("1000.00"),
                Decimal("101.00")
            )


    def test_invoice_amount_overflow(self):

        with self.assertRaises(ValueError):

            calculate_invoice_amounts(
                Decimal("9999999999.99"),
                Decimal("18.00")
            )


    def test_non_finite_price(self):

        with self.assertRaises(ValueError):

            calculate_invoice_amounts(
                Decimal("NaN"),
                Decimal("18.00")
            )


    def test_non_finite_tax(self):

        with self.assertRaises(ValueError):

            calculate_invoice_amounts(
                Decimal("1000.00"),
                Decimal("Infinity")
            )


class TestInvoiceNumbers(unittest.TestCase):

    # ==========================================
    # INVOICE NUMBER GENERATION
    # ==========================================

    def test_invoice_number_prefix(self):

        invoice_number = generate_invoice_number()

        self.assertTrue(
            invoice_number.startswith("BF-INV-")
        )


    def test_invoice_number_format(self):

        invoice_number = generate_invoice_number()

        pattern = (
            r"^BF-INV-\d{8}-[A-F0-9]{32}$"
        )

        self.assertIsNotNone(
            re.fullmatch(pattern, invoice_number)
        )


    def test_invoice_number_length(self):

        invoice_number = generate_invoice_number()

        self.assertEqual(
            len(invoice_number),
            48
        )


    def test_unique_invoice_numbers(self):

        invoice_numbers = {
            generate_invoice_number()
            for _ in range(1000)
        }

        self.assertEqual(
            len(invoice_numbers),
            1000
        )


class TestInvoiceService(unittest.TestCase):

    # ==========================================
    # TEST SETUP
    # ==========================================

    def setUp(self):

        self.db = MagicMock()

        self.subscription = MagicMock()
        self.subscription.id = 6
        self.subscription.customer_id = 1
        self.subscription.plan_id = 5
        self.subscription.status = "active"

        self.billing_cycle = MagicMock()
        self.billing_cycle.id = 1
        self.billing_cycle.subscription_id = 6
        self.billing_cycle.cycle_start_date = date.today()
        self.billing_cycle.cycle_end_date = date.today()

        self.invoice = MagicMock()
        self.invoice.id = 1
        self.invoice.subscription_id = 6
        self.invoice.billing_cycle_id = 1
        self.invoice.tax_rate = Decimal("18.00")
        self.invoice.status = "unpaid"


    # ==========================================
    # DUPLICATE INVOICE PREVENTION
    # ==========================================

    @patch(
        "app.services.invoice_service.generate_billing_cycle"
    )
    def test_existing_invoice_returned(
        self,
        mock_generate_cycle
    ):

        mock_generate_cycle.return_value = (
            self.billing_cycle
        )

        self.db.scalar.side_effect = [
            self.subscription,
            self.billing_cycle,
            self.invoice
        ]

        result = generate_invoice(
            db=self.db,
            subscription_id=6,
            tax_rate=Decimal("18.00"),
            performed_by="test@example.com"
        )

        self.assertIs(result, self.invoice)

        self.db.add.assert_not_called()

        self.db.commit.assert_not_called()


    @patch(
        "app.services.invoice_service.generate_billing_cycle"
    )
    def test_existing_invoice_different_tax(
        self,
        mock_generate_cycle
    ):

        mock_generate_cycle.return_value = (
            self.billing_cycle
        )

        self.db.scalar.side_effect = [
            self.subscription,
            self.billing_cycle,
            self.invoice
        ]

        with self.assertRaises(HTTPException) as context:

            generate_invoice(
                db=self.db,
                subscription_id=6,
                tax_rate=Decimal("10.00"),
                performed_by="test@example.com"
            )

        self.assertEqual(
            context.exception.status_code,
            409
        )

        self.db.add.assert_not_called()

        self.db.rollback.assert_called()


    # ==========================================
    # SUBSCRIPTION VALIDATION
    # ==========================================

    @patch(
        "app.services.invoice_service.generate_billing_cycle"
    )
    def test_subscription_not_found(
        self,
        mock_generate_cycle
    ):

        mock_generate_cycle.side_effect = HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

        with self.assertRaises(HTTPException) as context:

            generate_invoice(
                db=self.db,
                subscription_id=99999,
                tax_rate=Decimal("18.00"),
                performed_by="test@example.com"
            )

        self.assertEqual(
            context.exception.status_code,
            404
        )

        self.db.add.assert_not_called()


    @patch(
        "app.services.invoice_service.generate_billing_cycle"
    )
    def test_inactive_subscription(
        self,
        mock_generate_cycle
    ):

        mock_generate_cycle.return_value = (
            self.billing_cycle
        )

        self.subscription.status = "cancelled"

        self.db.scalar.return_value = (
            self.subscription
        )

        with self.assertRaises(HTTPException) as context:

            generate_invoice(
                db=self.db,
                subscription_id=6,
                tax_rate=Decimal("18.00"),
                performed_by="test@example.com"
            )

        self.assertEqual(
            context.exception.status_code,
            409
        )

        self.db.add.assert_not_called()


    # ==========================================
    # INVOICE RETRIEVAL
    # ==========================================

    def test_get_existing_invoice(self):

        self.db.execute.return_value.one_or_none.return_value = (
            self.invoice,
            "unpaid"
        )

        result = get_invoice(
            db=self.db,
            invoice_id=1
        )

        self.assertIs(result, self.invoice)

        self.assertEqual(
            result.monitoring_status,
            "unpaid"
        )


    def test_invoice_not_found(self):

        self.db.execute.return_value.one_or_none.return_value = None

        with self.assertRaises(HTTPException) as context:

            get_invoice(
                db=self.db,
                invoice_id=99999
            )

        self.assertEqual(
            context.exception.status_code,
            404
        )


if __name__ == "__main__":

    unittest.main()
