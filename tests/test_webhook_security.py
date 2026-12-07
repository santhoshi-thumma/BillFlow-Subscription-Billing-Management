"""
BillFlow - Subscription Billing Management

Webhook Cryptographic Security Tests

Milestone 2 - Task 3
"""

import unittest
import hashlib
import hmac

from unittest.mock import patch

from app.webhook_security import (
    WEBHOOK_SIGNATURE_HEADER,
    WEBHOOK_TIMESTAMP_HEADER,
    WebhookSecurityError,
    serialize_webhook_payload,
    build_webhook_signing_message,
    generate_webhook_signature,
    create_signed_webhook_headers,
    parse_webhook_timestamp,
    validate_webhook_timestamp,
    validate_webhook_signature_format,
    verify_webhook_signature,
)


class TestWebhookSecurity(unittest.TestCase):

    def setUp(self):

        self.timestamp = 1700000000

        self.tolerance = 300

        self.key = bytes.fromhex("ab" * 32)

        self.key_patcher = patch(
            "app.webhook_security.get_webhook_signing_key",
            return_value=self.key,
        )

        self.key_patcher.start()

        self.addCleanup(
            self.key_patcher.stop
        )

        self.tolerance_patcher = patch(
            "app.webhook_security.settings"
            ".PAYMENT_WEBHOOK_TOLERANCE_SECONDS",
            self.tolerance,
        )

        self.tolerance_patcher.start()

        self.addCleanup(
            self.tolerance_patcher.stop
        )

        self.payload = serialize_webhook_payload({
            "event_id": "BF-EVT-TEST-001",
            "event_type": "payment_success",
            "invoice_id": 1,
            "amount": "2122.82",
        })

        self.signature = generate_webhook_signature(
            self.payload,
            self.timestamp,
        )

    def verify(
        self,
        payload=None,
        signature=None,
        timestamp=None,
        current_timestamp=None,
    ):

        return verify_webhook_signature(
            payload=(
                self.payload
                if payload is None
                else payload
            ),

            signature_header=(
                self.signature
                if signature is None
                else signature
            ),

            timestamp_header=(
                str(self.timestamp)
                if timestamp is None
                else timestamp
            ),

            current_timestamp=(
                self.timestamp
                if current_timestamp is None
                else current_timestamp
            ),
        )

    # ========================================================
    # SIGNATURE GENERATION TESTS
    # ========================================================

    # TEST 1
    def test_payload_serialization(self):

        result = serialize_webhook_payload({
            "invoice_id": 1,
            "amount": "2122.82",
        })

        self.assertEqual(
            result,
            b'{"amount":"2122.82","invoice_id":1}',
        )

    # TEST 2
    def test_signing_message_format(self):

        result = build_webhook_signing_message(
            b'{}',
            self.timestamp,
        )

        self.assertEqual(
            result,
            b'1700000000.{}',
        )

    # TEST 3
    def test_signature_length(self):

        self.assertEqual(
            len(self.signature),
            67,
        )

    # TEST 4
    def test_signature_version(self):

        self.assertTrue(
            self.signature.startswith("v1=")
        )

    # TEST 5
    def test_signature_consistency(self):

        second_signature = (
            generate_webhook_signature(
                self.payload,
                self.timestamp,
            )
        )

        self.assertEqual(
            self.signature,
            second_signature,
        )

    # TEST 6
    def test_payload_change_changes_signature(self):

        modified_signature = (
            generate_webhook_signature(
                b'{"amount":"100.00"}',
                self.timestamp,
            )
        )

        self.assertNotEqual(
            self.signature,
            modified_signature,
        )

    # TEST 7
    def test_timestamp_change_changes_signature(self):

        modified_signature = (
            generate_webhook_signature(
                self.payload,
                self.timestamp + 1,
            )
        )

        self.assertNotEqual(
            self.signature,
            modified_signature,
        )

    # TEST 8
    def test_signed_headers(self):

        headers = create_signed_webhook_headers(
            self.payload,
            self.timestamp,
        )

        self.assertEqual(
            headers["Content-Type"],
            "application/json",
        )

        self.assertEqual(
            headers[WEBHOOK_SIGNATURE_HEADER],
            self.signature,
        )

        self.assertEqual(
            headers[WEBHOOK_TIMESTAMP_HEADER],
            str(self.timestamp),
        )

    # ========================================================
    # SIGNATURE VERIFICATION TESTS
    # ========================================================

    # TEST 9
    def test_valid_signature_accepted(self):

        self.assertTrue(
            self.verify()
        )

    # TEST 10
    def test_tampered_payload_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                payload=b'{"amount":"100.00"}'
            )

    # TEST 11
    def test_invalid_signature_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                signature="v1=" + "0" * 64
            )

    # TEST 12
    def test_missing_signature_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            verify_webhook_signature(
                self.payload,
                None,
                str(self.timestamp),
                current_timestamp=self.timestamp,
            )

    # TEST 13
    def test_missing_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            verify_webhook_signature(
                self.payload,
                self.signature,
                None,
                current_timestamp=self.timestamp,
            )

    # TEST 14
    def test_unsupported_signature_version(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                signature="v2=" + "0" * 64
            )

    # TEST 15
    def test_short_signature_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                signature="v1=123456"
            )

    # TEST 16
    def test_non_hexadecimal_signature_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                signature="v1=" + "z" * 64
            )

    # TEST 17
    def test_empty_payload_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(payload=b"")

    # TEST 18
    def test_non_bytes_payload_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(payload="{}")

    # ========================================================
    # TIMESTAMP AND REPLAY WINDOW TESTS
    # ========================================================

    # TEST 19
    def test_expired_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                current_timestamp=(
                    self.timestamp
                    + self.tolerance
                    + 1
                )
            )

    # TEST 20
    def test_future_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                current_timestamp=(
                    self.timestamp
                    - self.tolerance
                    - 1
                )
            )

    # TEST 21
    def test_timestamp_within_tolerance(self):

        self.assertTrue(
            self.verify(
                current_timestamp=(
                    self.timestamp + 100
                )
            )
        )

    # TEST 22
    def test_exact_expiration_boundary(self):

        self.assertTrue(
            self.verify(
                current_timestamp=(
                    self.timestamp
                    + self.tolerance
                )
            )
        )

    # TEST 23
    def test_exact_future_boundary(self):

        self.assertTrue(
            self.verify(
                current_timestamp=(
                    self.timestamp
                    - self.tolerance
                )
            )
        )

    # TEST 24
    def test_modified_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            self.verify(
                timestamp=str(
                    self.timestamp + 1
                )
            )

    # ========================================================
    # TIMESTAMP FORMAT TESTS
    # ========================================================

    # TEST 25
    def test_valid_timestamp_parsing(self):

        result = parse_webhook_timestamp(
            "1700000000"
        )

        self.assertEqual(
            result,
            1700000000,
        )

    # TEST 26
    def test_alphabetic_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp(
                "invalid"
            )

    # TEST 27
    def test_negative_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp("-100")

    # TEST 28
    def test_zero_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp("0")

    # TEST 29
    def test_decimal_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp(
                "1700000000.5"
            )

    # TEST 30
    def test_leading_zero_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp(
                "01700000000"
            )

    # TEST 31
    def test_whitespace_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp(
                " 1700000000 "
            )

    # TEST 32
    def test_oversized_timestamp_rejected(self):

        with self.assertRaises(
            WebhookSecurityError
        ):

            parse_webhook_timestamp(
                "12345678901234567890"
            )

    # TEST 33
    def test_signature_format_validation(self):

        result = validate_webhook_signature_format(
            self.signature
        )

        self.assertIsNone(result)

    # TEST 34
    def test_direct_timestamp_validation(self):

        result = validate_webhook_timestamp(
            timestamp=self.timestamp,
            current_timestamp=self.timestamp,
        )

        self.assertIsNone(result)

    # TEST 35
    def test_independent_hmac_calculation(self):

        expected = hmac.new(
            self.key,
            b"1700000000." + self.payload,
            hashlib.sha256,
        ).hexdigest()

        self.assertEqual(
            self.signature,
            "v1=" + expected,
        )

    # TEST 36
    def test_different_signing_key_rejected(self):

        with patch(
            "app.webhook_security.get_webhook_signing_key",
            return_value=bytes.fromhex("cd" * 32),
        ):

            with self.assertRaises(
                WebhookSecurityError
            ):

                self.verify()


if __name__ == "__main__":

    unittest.main()