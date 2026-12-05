
"""
BillFlow PDF Service Tests.

Tests PDF generation, document structure,
financial data and in-memory file handling.
"""

import unittest

from io import BytesIO
from datetime import date, datetime, timezone
from decimal import Decimal

from app.models import Invoice
from app.services.pdf_service import generate_invoice_pdf


class TestPDFService(unittest.TestCase):

    # ==========================================
    # TEST DATA
    # ==========================================

    def setUp(self):

        self.invoice = Invoice(
            id=1,

            invoice_number=(
                "BF-INV-20261205-"
                "1234567890ABCDEF1234567890ABCDEF"
            ),

            subscription_id=6,
            customer_id=1,
            billing_cycle_id=1,

            customer_name="Test Customer",
            customer_email="customer@example.com",
            company_name="Test Technologies",

            plan_name="Business",
            billing_interval="monthly",

            invoice_date=date(2026, 12, 5),
            due_date=date(2026, 12, 12),

            subtotal=Decimal("1799.00"),
            tax_rate=Decimal("18.00"),
            tax_amount=Decimal("323.82"),
            total_amount=Decimal("2122.82"),

            status="unpaid",

            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )


    # ==========================================
    # PDF DOCUMENT VALIDATION
    # ==========================================

    def test_pdf_generation(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertIsNotNone(result)


    def test_pdf_buffer_type(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertIsInstance(result, BytesIO)


    def test_pdf_header(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_pdf_end_marker(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().rstrip().endswith(b"%%EOF")
        )


    def test_pdf_not_empty(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertGreater(
            len(result.getvalue()),
            0
        )


    def test_pdf_buffer_position(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertEqual(result.tell(), 0)


    def test_pdf_buffer_readable(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(result.readable())


    # ==========================================
    # BILLING INTERVAL TESTS
    # ==========================================

    def test_monthly_invoice_pdf(self):

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_yearly_invoice_pdf(self):

        self.invoice.plan_name = "Enterprise Annual"

        self.invoice.billing_interval = "yearly"

        self.invoice.subtotal = Decimal("24999.00")

        self.invoice.tax_amount = Decimal("4499.82")

        self.invoice.total_amount = Decimal("29498.82")

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    # ==========================================
    # INVOICE STATUS TESTS
    # ==========================================

    def test_unpaid_invoice_pdf(self):

        self.invoice.status = "unpaid"

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_paid_invoice_pdf(self):

        self.invoice.status = "paid"

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_draft_invoice_pdf(self):

        self.invoice.status = "draft"

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_void_invoice_pdf(self):

        self.invoice.status = "void"

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    # ==========================================
    # FINANCIAL EDGE CASES
    # ==========================================

    def test_zero_tax_invoice(self):

        self.invoice.tax_rate = Decimal("0.00")

        self.invoice.tax_amount = Decimal("0.00")

        self.invoice.total_amount = Decimal("1799.00")

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_zero_amount_invoice(self):

        self.invoice.subtotal = Decimal("0.00")

        self.invoice.tax_amount = Decimal("0.00")

        self.invoice.total_amount = Decimal("0.00")

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    # ==========================================
    # CUSTOMER INFORMATION
    # ==========================================

    def test_missing_company_name(self):

        self.invoice.company_name = None

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_long_customer_name(self):

        self.invoice.customer_name = (
            "International Enterprise Technology "
            "and Digital Infrastructure Solutions"
        )

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    def test_special_characters(self):

        self.invoice.customer_name = (
            "Research & Development"
        )

        self.invoice.company_name = (
            "Technology <Solutions> Pvt Ltd"
        )

        result = generate_invoice_pdf(self.invoice)

        self.assertTrue(
            result.getvalue().startswith(b"%PDF-")
        )


    # ==========================================
    # DATA INTEGRITY
    # ==========================================

    def test_financial_data_unchanged(self):

        original_values = (
            self.invoice.subtotal,
            self.invoice.tax_rate,
            self.invoice.tax_amount,
            self.invoice.total_amount,
            self.invoice.status
        )

        generate_invoice_pdf(self.invoice)

        current_values = (
            self.invoice.subtotal,
            self.invoice.tax_rate,
            self.invoice.tax_amount,
            self.invoice.total_amount,
            self.invoice.status
        )

        self.assertEqual(
            original_values,
            current_values
        )


    def test_multiple_pdf_generations(self):

        first_pdf = generate_invoice_pdf(self.invoice)

        second_pdf = generate_invoice_pdf(self.invoice)

        self.assertIsNot(first_pdf, second_pdf)

        self.assertTrue(
            first_pdf.getvalue().startswith(b"%PDF-")
        )

        self.assertTrue(
            second_pdf.getvalue().startswith(b"%PDF-")
        )


if __name__ == "__main__":

    unittest.main()
