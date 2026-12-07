
"""
BillFlow Invoice API Tests.

Tests invoice endpoints, authentication,
request validation and error handling.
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


class TestInvoiceAPI(unittest.TestCase):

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

        self.invoice = {
            "id": 1,
            "invoice_number": (
                "BF-INV-20261205-"
                "1234567890ABCDEF1234567890ABCDEF"
            ),
            "subscription_id": 6,
            "customer_id": 1,
            "billing_cycle_id": 1,
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "company_name": "Test Technologies",
            "plan_name": "Business",
            "billing_interval": "monthly",
            "invoice_date": date(2026, 12, 5),
            "due_date": date(2026, 12, 12),
            "subtotal": Decimal("1799.00"),
            "tax_rate": Decimal("18.00"),
            "tax_amount": Decimal("323.82"),
            "total_amount": Decimal("2122.82"),
            "status": "unpaid",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }


    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )


    # ==========================================
    # INVOICE GENERATION
    # ==========================================

    @patch(
        "app.routers.invoices.invoice_service.generate_invoice"
    )
    def test_generate_invoice(self, mock_generate):

        mock_generate.return_value = self.invoice

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 6,
                "tax_rate": "18.00"
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], 1)

        self.assertEqual(
            Decimal(str(data["total_amount"])),
            Decimal("2122.82")
        )

        mock_generate.assert_called_once_with(
            db=self.db,
            subscription_id=6,
            tax_rate=Decimal("18.00"),
            performed_by="test@example.com"
        )


    @patch(
        "app.routers.invoices.invoice_service.generate_invoice"
    )
    def test_duplicate_invoice(self, mock_generate):

        mock_generate.return_value = self.invoice

        payload = {
            "subscription_id": 6,
            "tax_rate": "18.00"
        }

        first = self.client.post(
            "/invoices/generate",
            json=payload
        )

        second = self.client.post(
            "/invoices/generate",
            json=payload
        )

        self.assertEqual(first.status_code, 200)

        self.assertEqual(second.status_code, 200)

        self.assertEqual(
            first.json()["invoice_number"],
            second.json()["invoice_number"]
        )


    @patch(
        "app.routers.invoices.invoice_service.generate_invoice"
    )
    def test_subscription_not_found(self, mock_generate):

        mock_generate.side_effect = HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 99999,
                "tax_rate": "18.00"
            }
        )

        self.assertEqual(response.status_code, 404)


    @patch(
        "app.routers.invoices.invoice_service.generate_invoice"
    )
    def test_inactive_subscription(self, mock_generate):

        mock_generate.side_effect = HTTPException(
            status_code=409,
            detail=(
                "Only active subscriptions "
                "can generate invoices"
            )
        )

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 6,
                "tax_rate": "18.00"
            }
        )

        self.assertEqual(response.status_code, 409)


    # ==========================================
    # REQUEST VALIDATION
    # ==========================================

    def test_invalid_subscription_id(self):

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 0,
                "tax_rate": "18.00"
            }
        )

        self.assertEqual(response.status_code, 422)


    def test_negative_tax_rate(self):

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 6,
                "tax_rate": "-5.00"
            }
        )

        self.assertEqual(response.status_code, 422)


    def test_excessive_tax_rate(self):

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 6,
                "tax_rate": "101.00"
            }
        )

        self.assertEqual(response.status_code, 422)


    def test_missing_subscription_id(self):

        response = self.client.post(
            "/invoices/generate",
            json={
                "tax_rate": "18.00"
            }
        )

        self.assertEqual(response.status_code, 422)


    # ==========================================
    # INVOICE LISTING
    # ==========================================

    @patch(
        "app.routers.invoices.invoice_service.list_invoices"
    )
    def test_list_invoices(self, mock_list):

        mock_list.return_value = [self.invoice]

        response = self.client.get("/invoices")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(len(response.json()), 1)


    @patch(
        "app.routers.invoices.invoice_service.list_invoices"
    )
    def test_empty_invoice_list(self, mock_list):

        mock_list.return_value = []

        response = self.client.get("/invoices")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json(), [])


    @patch(
        "app.routers.invoices.invoice_service.list_invoices"
    )
    def test_search_invoices(self, mock_list):

        mock_list.return_value = [self.invoice]

        response = self.client.get(
            "/invoices",
            params={"search": "Business"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["search"],
            "Business"
        )


    @patch(
        "app.routers.invoices.invoice_service.list_invoices"
    )
    def test_status_filter(self, mock_list):

        mock_list.return_value = [self.invoice]

        response = self.client.get(
            "/invoices",
            params={"status": "unpaid"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["status"],
            "unpaid"
        )


    def test_invalid_status_filter(self):

        response = self.client.get(
            "/invoices",
            params={"status": "unknown"}
        )

        self.assertEqual(response.status_code, 422)


    @patch(
        "app.routers.invoices.invoice_service.list_invoices"
    )
    def test_date_filter(self, mock_list):

        mock_list.return_value = [self.invoice]

        response = self.client.get(
            "/invoices",
            params={
                "date_from": "2026-12-01",
                "date_to": "2026-12-31"
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["date_from"],
            date(2026, 12, 1)
        )

        self.assertEqual(
            mock_list.call_args.kwargs["date_to"],
            date(2026, 12, 31)
        )


    def test_invalid_date_format(self):

        response = self.client.get(
            "/invoices",
            params={"date_from": "invalid-date"}
        )

        self.assertEqual(response.status_code, 422)


    def test_invalid_date_range(self):

        response = self.client.get(
            "/invoices",
            params={
                "date_from": "2026-12-31",
                "date_to": "2026-12-01"
            }
        )

        self.assertEqual(response.status_code, 422)

        self.db.scalars.assert_not_called()


    @patch(
        "app.routers.invoices.invoice_service.list_invoices"
    )
    def test_pagination(self, mock_list):

        mock_list.return_value = [self.invoice]

        response = self.client.get(
            "/invoices",
            params={
                "skip": 0,
                "limit": 10
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_list.call_args.kwargs["limit"],
            10
        )

        self.assertEqual(
            mock_list.call_args.kwargs["skip"],
            0
        )


    def test_invalid_pagination_limit(self):

        response = self.client.get(
            "/invoices",
            params={"limit": 101}
        )

        self.assertEqual(response.status_code, 422)


    def test_negative_offset(self):

        response = self.client.get(
            "/invoices",
            params={"skip": -1}
        )

        self.assertEqual(response.status_code, 422)


    # ==========================================
    # INVOICE DETAILS
    # ==========================================

    @patch(
        "app.routers.invoices.invoice_service.get_invoice"
    )
    def test_get_invoice_by_id(self, mock_get):

        mock_get.return_value = self.invoice

        response = self.client.get("/invoices/1")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(response.json()["id"], 1)


    @patch(
        "app.routers.invoices.invoice_service.get_invoice"
    )
    def test_invoice_not_found(self, mock_get):

        mock_get.side_effect = HTTPException(
            status_code=404,
            detail="Invoice not found"
        )

        response = self.client.get(
            "/invoices/99999"
        )

        self.assertEqual(response.status_code, 404)


    def test_invalid_invoice_id(self):

        response = self.client.get("/invoices/0")

        self.assertEqual(response.status_code, 422)


    # ==========================================
    # AUTHENTICATION SECURITY
    # ==========================================

    def test_unauthorized_invoice_list(self):

        app.dependency_overrides.pop(
            get_current_user,
            None
        )

        response = self.client.get("/invoices")

        self.assertEqual(response.status_code, 401)


    def test_unauthorized_invoice_generation(self):

        app.dependency_overrides.pop(
            get_current_user,
            None
        )

        response = self.client.post(
            "/invoices/generate",
            json={
                "subscription_id": 6,
                "tax_rate": "18.00"
            }
        )

        self.assertEqual(response.status_code, 401)


    def test_unauthorized_invoice_details(self):

        app.dependency_overrides.pop(
            get_current_user,
            None
        )

        response = self.client.get("/invoices/1")

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":

    unittest.main()
