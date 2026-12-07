
"""
BillFlow PDF Download API Tests.

Tests authenticated PDF downloads,
response headers, validation and error handling.
"""

import unittest

from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user


class TestPDFAPI(unittest.TestCase):

    # ==========================================
    # TEST SETUP
    # ==========================================

    def setUp(self):

        self.db = MagicMock()

        self.user = SimpleNamespace(
            id=1,
            email="test@example.com",
            full_name="Test Administrator",
            is_active=True,
            role="admin",
        )

        self.invoice = SimpleNamespace(id=1)

        self.pdf_content = (
            b"%PDF-1.4\n"
            b"BillFlow Test Invoice\n"
            b"%%EOF\n"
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

        self.get_invoice_patcher = patch(
            "app.routers.invoices.invoice_service.get_invoice"
        )

        self.generate_pdf_patcher = patch(
            "app.routers.invoices.generate_invoice_pdf"
        )

        self.mock_get_invoice = (
            self.get_invoice_patcher.start()
        )

        self.mock_generate_pdf = (
            self.generate_pdf_patcher.start()
        )

        self.mock_get_invoice.return_value = (
            self.invoice
        )

        self.mock_generate_pdf.side_effect = (
            lambda invoice: BytesIO(self.pdf_content)
        )


    def tearDown(self):

        self.get_invoice_patcher.stop()

        self.generate_pdf_patcher.stop()

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )


    # ==========================================
    # SUCCESSFUL PDF DOWNLOADS
    # ==========================================

    def test_download_invoice_pdf(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.status_code,
            200
        )


    def test_pdf_content_type(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.headers["content-type"],
            "application/pdf"
        )


    def test_pdf_filename(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.headers["content-disposition"],
            'attachment; filename="BillFlow-Invoice-1.pdf"'
        )


    def test_second_invoice_filename(self):

        self.mock_get_invoice.return_value = (
            SimpleNamespace(id=2)
        )

        response = self.client.get(
            "/invoices/2/pdf"
        )

        self.assertEqual(
            response.status_code,
            200
        )

        self.assertEqual(
            response.headers["content-disposition"],
            'attachment; filename="BillFlow-Invoice-2.pdf"'
        )


    def test_pdf_response_content(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.content,
            self.pdf_content
        )


    def test_pdf_header(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertTrue(
            response.content.startswith(b"%PDF-")
        )


    def test_pdf_end_marker(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertTrue(
            response.content.rstrip().endswith(b"%%EOF")
        )


    # ==========================================
    # SECURITY RESPONSE HEADERS
    # ==========================================

    def test_cache_control_header(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.headers["cache-control"],
            "no-store"
        )


    def test_content_type_security_header(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.headers["x-content-type-options"],
            "nosniff"
        )


    # ==========================================
    # SERVICE INTEGRATION
    # ==========================================

    def test_invoice_service_called(self):

        self.client.get("/invoices/1/pdf")

        self.mock_get_invoice.assert_called_once_with(
            db=self.db,
            invoice_id=1
        )


    def test_pdf_service_called(self):

        self.client.get("/invoices/1/pdf")

        self.mock_generate_pdf.assert_called_once_with(
            self.invoice
        )


    def test_download_does_not_modify_database(self):

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.status_code,
            200
        )

        self.db.add.assert_not_called()

        self.db.delete.assert_not_called()

        self.db.commit.assert_not_called()

        self.db.flush.assert_not_called()


    def test_repeated_pdf_download(self):

        first = self.client.get(
            "/invoices/1/pdf"
        )

        second = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            first.status_code,
            200
        )

        self.assertEqual(
            second.status_code,
            200
        )

        self.assertEqual(
            first.content,
            second.content
        )

        self.db.commit.assert_not_called()


    # ==========================================
    # INVALID INVOICE REQUESTS
    # ==========================================

    def test_invoice_not_found(self):

        self.mock_get_invoice.side_effect = (
            HTTPException(
                status_code=404,
                detail="Invoice not found"
            )
        )

        response = self.client.get(
            "/invoices/99999/pdf"
        )

        self.assertEqual(
            response.status_code,
            404
        )

        self.assertEqual(
            response.json()["detail"],
            "Invoice not found"
        )

        self.mock_generate_pdf.assert_not_called()


    def test_zero_invoice_id(self):

        response = self.client.get(
            "/invoices/0/pdf"
        )

        self.assertEqual(
            response.status_code,
            422
        )

        self.mock_get_invoice.assert_not_called()


    def test_negative_invoice_id(self):

        response = self.client.get(
            "/invoices/-1/pdf"
        )

        self.assertEqual(
            response.status_code,
            422
        )

        self.mock_get_invoice.assert_not_called()


    def test_invalid_invoice_id_type(self):

        response = self.client.get(
            "/invoices/abc/pdf"
        )

        self.assertEqual(
            response.status_code,
            422
        )

        self.mock_get_invoice.assert_not_called()


    # ==========================================
    # AUTHENTICATION SECURITY
    # ==========================================

    def test_unauthorized_pdf_download(self):

        app.dependency_overrides.pop(
            get_current_user,
            None
        )

        response = self.client.get(
            "/invoices/1/pdf"
        )

        self.assertEqual(
            response.status_code,
            401
        )

        self.mock_get_invoice.assert_not_called()

        self.mock_generate_pdf.assert_not_called()


    def test_invalid_authentication_token(self):

        app.dependency_overrides.pop(
            get_current_user,
            None
        )

        response = self.client.get(
            "/invoices/1/pdf",
            headers={
                "Authorization": "Bearer invalid-token"
            }
        )

        self.assertEqual(
            response.status_code,
            401
        )

        self.mock_generate_pdf.assert_not_called()


    # ==========================================
    # PDF GENERATION FAILURE
    # ==========================================

    def test_pdf_generation_failure(self):

        self.mock_generate_pdf.side_effect = (
            RuntimeError("PDF generation failed")
        )

        with TestClient(
            app,
            raise_server_exceptions=False
        ) as client:

            response = client.get(
                "/invoices/1/pdf"
            )

        self.assertEqual(
            response.status_code,
            500
        )

        self.db.commit.assert_not_called()


if __name__ == "__main__":

    unittest.main()
