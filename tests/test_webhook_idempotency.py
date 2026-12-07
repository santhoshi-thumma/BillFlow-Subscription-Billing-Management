"""
BillFlow - Subscription Billing Management

Webhook Idempotency and Duplicate Protection Tests

Milestone 2 - Task 3
"""

import unittest

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    Subscription,
    WebhookEvent,
)

from app.schemas import WebhookEventRequest

from app.services.webhook_service import (
    get_existing_webhook_event,
    validate_duplicate_webhook,
    process_payment_webhook,
)


SERVICE = "app.services.webhook_service"


class TestWebhookIdempotency(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.now = datetime.now(timezone.utc)

        self.event = WebhookEventRequest(
            event_id="BF-EVT-TEST-001",
            event_type="payment_success",
            payment_reference="BF-PAY-TEST-001",
            gateway_transaction_id="BF-GW-TEST-001",
            invoice_id=1,
            amount=Decimal("2122.82"),
            currency="INR",
            event_timestamp=self.now,
        )

        self.existing_event = WebhookEvent(
            id=101,
            event_id=self.event.event_id,
            payment_id=201,
            event_type="payment_success",
            payload=self.event.model_dump(
                mode="json"
            ),
            status="processed",
            received_at=self.now,
            processed_at=self.now,
        )

        self.invoice = Invoice(
            id=1,
            subscription_id=6,
            total_amount=Decimal("2122.82"),
            status="paid",
        )

        self.subscription = Subscription(
            id=6,
            status="active",
        )

    # ========================================================
    # HELPER FOR CONFLICTING PAYLOAD TESTS
    # ========================================================

    def assert_payload_conflict(self, changes):

        payload = self.event.model_dump(
            mode="python"
        )

        payload.update(changes)

        modified_event = (
            WebhookEventRequest.model_validate(
                payload
            )
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_duplicate_webhook(
                existing_event=self.existing_event,
                event=modified_event,
            )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # ========================================================
    # TEST 1 - IDENTICAL DUPLICATE EVENT
    # ========================================================

    def test_identical_duplicate_event(self):

        result = validate_duplicate_webhook(
            existing_event=self.existing_event,
            event=self.event,
        )

        self.assertIsNone(result)

    # ========================================================
    # TEST 2 - DIFFERENT AMOUNT
    # ========================================================

    def test_duplicate_different_amount(self):

        self.assert_payload_conflict({
            "amount": Decimal("1000.00"),
        })

    # ========================================================
    # TEST 3 - DIFFERENT INVOICE
    # ========================================================

    def test_duplicate_different_invoice(self):

        self.assert_payload_conflict({
            "invoice_id": 2,
        })

    # ========================================================
    # TEST 4 - DIFFERENT EVENT TYPE
    # ========================================================

    def test_duplicate_different_event_type(self):

        self.assert_payload_conflict({
            "event_type": "payment_failed",
        })

    # ========================================================
    # TEST 5 - DIFFERENT PAYMENT REFERENCE
    # ========================================================

    def test_duplicate_different_payment_reference(self):

        self.assert_payload_conflict({
            "payment_reference": "BF-PAY-OTHER-001",
        })

    # ========================================================
    # TEST 6 - DIFFERENT GATEWAY TRANSACTION
    # ========================================================

    def test_duplicate_different_gateway_transaction(self):

        self.assert_payload_conflict({
            "gateway_transaction_id": "BF-GW-OTHER-001",
        })

    # ========================================================
    # TEST 7 - DIFFERENT EVENT TIMESTAMP
    # ========================================================

    def test_duplicate_different_timestamp(self):

        self.assert_payload_conflict({
            "event_timestamp": (
                self.now + timedelta(seconds=10)
            ),
        })

    # ========================================================
    # TEST 8 - EXISTING PENDING EVENT
    # ========================================================

    def test_pending_event_rejected(self):

        self.existing_event.status = "pending"

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_duplicate_webhook(
                existing_event=self.existing_event,
                event=self.event,
            )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # ========================================================
    # TEST 9 - EXISTING FAILED EVENT
    # ========================================================

    def test_failed_event_rejected(self):

        self.existing_event.status = "failed"

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_duplicate_webhook(
                existing_event=self.existing_event,
                event=self.event,
            )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # ========================================================
    # TEST 10 - NEW EVENT LOOKUP
    # ========================================================

    def test_new_event_lookup(self):

        self.db.scalar.return_value = None

        result = get_existing_webhook_event(
            db=self.db,
            event_id="BF-EVT-NEW-001",
        )

        self.assertIsNone(result)

        self.db.scalar.assert_called_once()

    # ========================================================
    # TEST 11 - EXISTING EVENT LOOKUP
    # ========================================================

    def test_existing_event_lookup(self):

        self.db.scalar.return_value = (
            self.existing_event
        )

        result = get_existing_webhook_event(
            db=self.db,
            event_id=self.event.event_id,
        )

        self.assertEqual(
            result.id,
            101,
        )

        self.assertEqual(
            result.event_id,
            self.event.event_id,
        )

        self.db.scalar.assert_called_once()

    # ========================================================
    # TEST 12 - DUPLICATE EVENT PROCESSING
    # ========================================================

    def test_duplicate_event_does_not_reprocess(self):

        with patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        ), patch(
            f"{SERVICE}.get_existing_webhook_event",
            return_value=self.existing_event,
        ), patch(
            f"{SERVICE}.lock_webhook_payment",
        ) as mock_payment_lock, patch(
            f"{SERVICE}.apply_webhook_event",
        ) as mock_apply:

            response = process_payment_webhook(
                db=self.db,
                event=self.event,
            )

        self.assertTrue(
            response.duplicate_event
        )

        self.assertEqual(
            response.status.value,
            "processed",
        )

        self.assertEqual(
            response.event_id,
            self.event.event_id,
        )

        mock_payment_lock.assert_not_called()

        mock_apply.assert_not_called()

        self.db.add.assert_not_called()

        self.db.flush.assert_not_called()

        self.db.commit.assert_called_once()

        self.db.rollback.assert_not_called()

    # ========================================================
    # TEST 13 - CONFLICTING DUPLICATE PROCESSING
    # ========================================================

    def test_conflicting_duplicate_rolls_back(self):

        payload = self.event.model_dump(
            mode="python"
        )

        payload["amount"] = Decimal("500.00")

        modified_event = (
            WebhookEventRequest.model_validate(
                payload
            )
        )

        with patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        ), patch(
            f"{SERVICE}.get_existing_webhook_event",
            return_value=self.existing_event,
        ), patch(
            f"{SERVICE}.apply_webhook_event",
        ) as mock_apply:

            with self.assertRaises(
                HTTPException
            ) as context:

                process_payment_webhook(
                    db=self.db,
                    event=modified_event,
                )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        mock_apply.assert_not_called()

        self.db.add.assert_not_called()

        self.db.commit.assert_not_called()

        self.db.rollback.assert_called_once()


if __name__ == "__main__":

    unittest.main()