
"""
BillFlow - Secure Webhook REST API Tests

Milestone 2 - Task 3

Tests authentication, payload validation,
webhook responses and service error handling.
"""

import unittest

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from sqlalchemy.orm import Session

from app.main import app
from app.config import settings
from app.database import get_db

from app.webhook_security import (
    WEBHOOK_SIGNATURE_HEADER,
    WEBHOOK_TIMESTAMP_HEADER,
    generate_webhook_timestamp,
    create_signed_webhook_headers,
    serialize_webhook_payload,
)


class TestWebhookAPI(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        self.client = TestClient(app)

        self.url = "/webhooks/payment"

        self.payload = {
            "event_id": "BF-EVT-API-TEST-001",
            "event_type": "payment_success",
            "payment_reference": "BF-PAY-TEST-001",
            "gateway_transaction_id": "BF-GW-TEST-001",
            "invoice_id": 1,
            "amount": "2122.82",
            "currency": "INR",
            "failure_reason": None,
            "event_timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        self.service_patcher = patch(
            "app.routers.webhooks.process_payment_webhook"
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

    # ========================================================
    # HELPER METHODS
    # ========================================================

    def build_headers(
        self,
        payload,
        timestamp=None,
    ):

        if timestamp is None:

            timestamp = generate_webhook_timestamp()

        return create_signed_webhook_headers(
            payload,
            timestamp,
        )

    def send_signed_request(
        self,
        payload=None,
        timestamp=None,
    ):

        if payload is None:

            payload = serialize_webhook_payload(
                self.payload
            )

        headers = self.build_headers(
            payload,
            timestamp,
        )

        return self.client.post(
            self.url,
            content=payload,
            headers=headers,
        )

    def build_response(
        self,
        duplicate=False,
    ):

        return {
            "message": (
                "Existing webhook event returned"
                if duplicate
                else "Webhook processed successfully"
            ),
            "event_id": self.payload["event_id"],
            "status": "processed",
            "duplicate_event": duplicate,
        }

    def assert_rejected(
        self,
        response,
        expected_status,
    ):

        self.assertEqual(
            response.status_code,
            expected_status,
            response.text,
        )

        self.service.assert_not_called()

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_01_missing_signature(self):

        payload = serialize_webhook_payload(
            self.payload
        )

        headers = self.build_headers(payload)

        headers.pop(WEBHOOK_SIGNATURE_HEADER)

        response = self.client.post(
            self.url,
            content=payload,
            headers=headers,
        )

        self.assert_rejected(response, 401)

    def test_02_missing_timestamp(self):

        payload = serialize_webhook_payload(
            self.payload
        )

        headers = self.build_headers(payload)

        headers.pop(WEBHOOK_TIMESTAMP_HEADER)

        response = self.client.post(
            self.url,
            content=payload,
            headers=headers,
        )

        self.assert_rejected(response, 401)

    def test_03_invalid_signature(self):

        payload = serialize_webhook_payload(
            self.payload
        )

        headers = self.build_headers(payload)

        headers[WEBHOOK_SIGNATURE_HEADER] = (
            "v1=" + "0" * 64
        )

        response = self.client.post(
            self.url,
            content=payload,
            headers=headers,
        )

        self.assert_rejected(response, 401)

    def test_04_expired_timestamp(self):

        timestamp = (
            generate_webhook_timestamp()
            - settings.PAYMENT_WEBHOOK_TOLERANCE_SECONDS
            - 60
        )

        response = self.send_signed_request(
            timestamp=timestamp
        )

        self.assert_rejected(response, 401)

    def test_05_future_timestamp(self):

        timestamp = (
            generate_webhook_timestamp()
            + settings.PAYMENT_WEBHOOK_TOLERANCE_SECONDS
            + 60
        )

        response = self.send_signed_request(
            timestamp=timestamp
        )

        self.assert_rejected(response, 401)

    def test_06_tampered_payload(self):

        original_payload = (
            serialize_webhook_payload(
                self.payload
            )
        )

        headers = self.build_headers(
            original_payload
        )

        modified_payload = (
            serialize_webhook_payload({
                **self.payload,
                "amount": "100.00",
            })
        )

        response = self.client.post(
            self.url,
            content=modified_payload,
            headers=headers,
        )

        self.assert_rejected(response, 401)

    # ========================================================
    # PAYLOAD VALIDATION TESTS
    # ========================================================

    def test_07_unsupported_content_type(self):

        response = self.client.post(
            self.url,
            content=b"test payload",
            headers={
                "Content-Type": "text/plain"
            },
        )

        self.assert_rejected(response, 415)

    def test_08_oversized_payload(self):

        response = self.client.post(
            self.url,
            content=b"x" * 65537,
            headers={
                "Content-Type": "application/json"
            },
        )

        self.assert_rejected(response, 413)

    def test_09_invalid_json(self):

        response = self.send_signed_request(
            payload=b'{"event_id":'
        )

        self.assert_rejected(response, 400)

    def test_10_invalid_event_schema(self):

        response = self.send_signed_request(
            payload=b"{}"
        )

        self.assert_rejected(response, 422)

    def test_11_duplicate_json_keys(self):

        payload = (
            b'{"amount":"2122.82",'
            b'"amount":"100.00"}'
        )

        response = self.send_signed_request(
            payload=payload
        )

        self.assert_rejected(response, 400)

    # ========================================================
    # WEBHOOK PROCESSING RESPONSE TESTS
    # ========================================================

    def test_12_successful_webhook_processing(self):

        self.service.return_value = (
            self.build_response()
        )

        response = self.send_signed_request()

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        data = response.json()

        self.assertEqual(
            data["status"],
            "processed",
        )

        self.assertEqual(
            data["event_id"],
            self.payload["event_id"],
        )

        self.assertFalse(
            data["duplicate_event"]
        )

        self.service.assert_called_once()

        arguments = self.service.call_args.kwargs

        self.assertIs(
            arguments["db"],
            self.db,
        )

        self.assertEqual(
            arguments["event"].event_id,
            self.payload["event_id"],
        )

        self.assertEqual(
            arguments["event"].event_type.value,
            "payment_success",
        )

    def test_13_duplicate_webhook_event(self):

        self.service.return_value = (
            self.build_response(
                duplicate=True
            )
        )

        response = self.send_signed_request()

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTrue(
            response.json()["duplicate_event"]
        )

        self.service.assert_called_once()

    def test_14_failed_payment_event(self):

        self.payload["event_type"] = (
            "payment_failed"
        )

        self.payload["failure_reason"] = (
            "Simulated payment failure"
        )

        self.service.return_value = (
            self.build_response()
        )

        response = self.send_signed_request()

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.json()["status"],
            "processed",
        )

        self.service.assert_called_once()

        event = (
            self.service.call_args.kwargs["event"]
        )

        self.assertEqual(
            event.event_type.value,
            "payment_failed",
        )

        self.assertEqual(
            event.failure_reason,
            "Simulated payment failure",
        )

    # ========================================================
    # SERVICE ERROR HANDLING TESTS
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

        response = self.send_signed_request()

        self.assertEqual(
            response.status_code,
            status_code,
        )

        self.assertEqual(
            response.json()["detail"],
            detail,
        )

        self.service.assert_called_once()

    def test_15_payment_not_found(self):

        self.assert_service_error(
            404,
            "Payment not found",
        )

    def test_16_conflicting_webhook_event(self):

        self.assert_service_error(
            409,
            "Conflicting webhook event",
        )

    def test_17_invalid_payment_transition(self):

        self.assert_service_error(
            409,
            "Invalid payment status transition",
        )


if __name__ == "__main__":

    unittest.main()
