
"""
BillFlow - Payment REST API Tests

Milestone 2 - Task 3

Tests authentication, request validation,
payment responses and service error handling.
"""

import unittest

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from sqlalchemy.orm import Session

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user


class TestPaymentAPI(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.user = SimpleNamespace(
            id=1,
            email="tester@billflow.local",
            is_active=True,
            role="admin",
        )

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.client = TestClient(app)

        self.url = "/payments/process"

        self.payload = {
            "invoice_id": 1,
            "amount": "2122.82",
            "payment_method": "mock_card",
            "request_id": "BF-API-TEST-001",
        }

        self.service_patcher = patch(
            "app.routers.payments.process_payment"
        )

        self.service = self.service_patcher.start()

        self.addCleanup(
            self.service_patcher.stop
        )

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

    def build_response(
        self,
        payment_status="success",
        duplicate=False,
    ):

        now = datetime.now(
            timezone.utc
        ).isoformat()

        successful = payment_status == "success"

        return {
            "message": (
                "Existing payment returned. "
                "No duplicate transaction created."
                if duplicate
                else (
                    "Payment processed successfully"
                    if successful
                    else "Payment failed"
                )
            ),
            "payment": {
                "id": 1,
                "invoice_id": 1,
                "payment_reference": "BF-PAY-TEST-001",
                "request_id": "BF-API-TEST-001",
                "gateway_transaction_id": "BF-GW-TEST-001",
                "amount": "2122.82",
                "payment_method": "mock_card",
                "status": payment_status,
                "failure_reason": (
                    None if successful
                    else "Simulated payment failure"
                ),
                "payment_date": now,
                "refunded_at": None,
                "created_at": now,
                "updated_at": now,
            },
            "invoice_status": (
                "paid" if successful else "failed"
            ),
            "subscription_status": (
                "active" if successful else "past_due"
            ),
            "webhook_event_id": "BF-EVT-TEST-001",
            "duplicate_request": duplicate,
            "currency": "INR",
        }

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_01_missing_authentication(self):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 401)
        self.service.assert_not_called()

    def test_02_invalid_authentication(self):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.post(
            self.url,
            json=self.payload,
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)
        self.service.assert_not_called()

    # ========================================================
    # REQUEST VALIDATION TESTS
    # ========================================================

    def assert_invalid_payload(self, payload):

        response = self.client.post(
            self.url,
            json=payload,
        )

        self.assertEqual(response.status_code, 422)
        self.service.assert_not_called()

    def test_03_zero_invoice_id(self):

        self.assert_invalid_payload({
            **self.payload,
            "invoice_id": 0,
        })

    def test_04_missing_invoice_id(self):

        payload = self.payload.copy()
        payload.pop("invoice_id")

        self.assert_invalid_payload(payload)

    def test_05_zero_amount(self):

        self.assert_invalid_payload({
            **self.payload,
            "amount": "0.00",
        })

    def test_06_negative_amount(self):

        self.assert_invalid_payload({
            **self.payload,
            "amount": "-100.00",
        })

    def test_07_invalid_decimal_precision(self):

        self.assert_invalid_payload({
            **self.payload,
            "amount": "2122.821",
        })

    def test_08_invalid_payment_method(self):

        self.assert_invalid_payload({
            **self.payload,
            "payment_method": "unsupported_method",
        })

    def test_09_invalid_request_id(self):

        self.assert_invalid_payload({
            **self.payload,
            "request_id": "abc",
        })

    # ========================================================
    # PAYMENT RESPONSE TESTS
    # ========================================================

    def test_10_successful_payment(self):

        self.service.return_value = (
            self.build_response("success")
        )

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["payment"]["status"],
            "success",
        )

        self.assertEqual(
            data["invoice_status"],
            "paid",
        )

        self.assertEqual(
            data["subscription_status"],
            "active",
        )

        self.assertFalse(
            data["duplicate_request"]
        )

        self.service.assert_called_once()

        arguments = self.service.call_args.kwargs

        self.assertIs(arguments["db"], self.db)

        self.assertEqual(
            arguments["performed_by"],
            self.user.email,
        )

        self.assertEqual(
            arguments["request"].invoice_id,
            1,
        )

    def test_11_failed_payment(self):

        self.service.return_value = (
            self.build_response("failed")
        )

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["payment"]["status"],
            "failed",
        )

        self.assertEqual(
            data["invoice_status"],
            "failed",
        )

        self.assertEqual(
            data["subscription_status"],
            "past_due",
        )

        self.service.assert_called_once()

    def test_12_duplicate_payment(self):

        self.service.return_value = (
            self.build_response(
                "success",
                duplicate=True,
            )
        )

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            response.json()["duplicate_request"]
        )

        self.service.assert_called_once()

    # ========================================================
    # SERVICE ERROR TESTS
    # ========================================================

    def assert_service_error(
        self,
        status_code,
        detail,
    ):

        self.service.side_effect = HTTPException(
            status_code=status_code,
            detail=detail,
        )

        response = self.client.post(
            self.url,
            json=self.payload,
        )

        self.assertEqual(
            response.status_code,
            status_code,
        )

        self.assertEqual(
            response.json()["detail"],
            detail,
        )

        self.service.assert_called_once()

    def test_13_invoice_not_found(self):

        self.assert_service_error(
            404,
            "Invoice not found",
        )

    def test_14_invoice_already_paid(self):

        self.assert_service_error(
            409,
            "Invoice is already paid",
        )

    def test_15_incorrect_payment_amount(self):

        self.assert_service_error(
            422,
            "Payment amount must match invoice total",
        )


if __name__ == "__main__":

    unittest.main()
