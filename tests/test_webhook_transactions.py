"""
BillFlow - Subscription Billing Management

Webhook Transaction and Business Logic Tests

Milestone 2 - Task 3
"""

import unittest

from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Payment,
    Invoice,
    Subscription,
    WebhookEvent,
)

from app.schemas import WebhookEventRequest

from app.services.webhook_service import (
    is_valid_payment_transition,
    validate_webhook_payment,
    apply_webhook_event,
    process_payment_webhook,
    update_subscription_after_refund,
)


SERVICE = "app.services.webhook_service"


class TestWebhookTransactions(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.db.scalar.return_value = None

        self.now = datetime.now(timezone.utc)

        self.payment = Payment(
            id=101,
            invoice_id=1,
            payment_reference="BF-PAY-TEST-001",
            gateway_transaction_id="BF-GW-TEST-001",
            request_id="TEST-REQUEST-001",
            amount=Decimal("2122.82"),
            payment_method="mock_card",
            status="pending",
        )

        self.invoice = Invoice(
            id=1,
            subscription_id=6,
            total_amount=Decimal("2122.82"),
            status="unpaid",
        )

        self.subscription = Subscription(
            id=6,
            status="active",
        )

        self.event = WebhookEventRequest(
            event_id="BF-EVT-TEST-001",
            event_type="payment_success",
            payment_reference=self.payment.payment_reference,
            gateway_transaction_id=(
                self.payment.gateway_transaction_id
            ),
            invoice_id=1,
            amount=Decimal("2122.82"),
            currency="INR",
            event_timestamp=self.now,
        )

        self.actor = "webhook@billflow.local"

    # ========================================================
    # TEST HELPERS
    # ========================================================

    def create_event(self, **changes):

        payload = self.event.model_dump(
            mode="python"
        )

        payload.update(changes)

        return WebhookEventRequest.model_validate(
            payload
        )

    def apply_event(self, event=None):

        apply_webhook_event(
            db=self.db,
            payment=self.payment,
            invoice=self.invoice,
            subscription=self.subscription,
            event=event or self.event,
            performed_by=self.actor,
        )

    def prepare_refund(self):

        self.payment.status = "success"

        self.payment.payment_date = (
            self.now - timedelta(minutes=10)
        )

        self.invoice.status = "paid"

        return self.create_event(
            event_type="payment_refunded"
        )

    def assert_validation_error(
        self,
        event,
        expected_status,
    ):

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_webhook_payment(
                payment=self.payment,
                invoice=self.invoice,
                event=event,
            )

        self.assertEqual(
            context.exception.status_code,
            expected_status,
        )

    # ========================================================
    # PAYMENT TRANSITION TESTS
    # ========================================================

    # TEST 1
    def test_pending_to_success_allowed(self):

        self.assertTrue(
            is_valid_payment_transition(
                "pending",
                "success",
            )
        )

    # TEST 2
    def test_pending_to_failed_allowed(self):

        self.assertTrue(
            is_valid_payment_transition(
                "pending",
                "failed",
            )
        )

    # TEST 3
    def test_success_to_refunded_allowed(self):

        self.assertTrue(
            is_valid_payment_transition(
                "success",
                "refunded",
            )
        )

    # TEST 4
    def test_success_to_failed_rejected(self):

        self.assertFalse(
            is_valid_payment_transition(
                "success",
                "failed",
            )
        )

    # TEST 5
    def test_failed_to_success_rejected(self):

        self.assertFalse(
            is_valid_payment_transition(
                "failed",
                "success",
            )
        )

    # TEST 6
    def test_refunded_to_success_rejected(self):

        self.assertFalse(
            is_valid_payment_transition(
                "refunded",
                "success",
            )
        )

    # ========================================================
    # WEBHOOK TRANSACTION VALIDATION TESTS
    # ========================================================

    # TEST 7
    def test_valid_transaction_details(self):

        result = validate_webhook_payment(
            payment=self.payment,
            invoice=self.invoice,
            event=self.event,
        )

        self.assertIsNone(result)

    # TEST 8
    def test_invoice_identifier_mismatch(self):

        event = self.create_event(
            invoice_id=2
        )

        self.assert_validation_error(
            event,
            409,
        )

    # TEST 9
    def test_gateway_transaction_mismatch(self):

        event = self.create_event(
            gateway_transaction_id="BF-GW-INVALID"
        )

        self.assert_validation_error(
            event,
            409,
        )

    # TEST 10
    def test_payment_amount_mismatch(self):

        event = self.create_event(
            amount=Decimal("100.00")
        )

        self.assert_validation_error(
            event,
            422,
        )

    # TEST 11
    def test_invoice_amount_mismatch(self):

        self.invoice.total_amount = Decimal(
            "5000.00"
        )

        self.assert_validation_error(
            self.event,
            422,
        )

    # TEST 12
    def test_missing_event_timezone(self):

        event = self.create_event(
            event_timestamp=self.now.replace(
                tzinfo=None
            )
        )

        self.assert_validation_error(
            event,
            422,
        )

    # ========================================================
    # PAYMENT SUCCESS TESTS
    # ========================================================

    # TEST 13
    def test_success_updates_payment(self):

        self.apply_event()

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertIsNone(
            self.payment.failure_reason
        )

        self.assertEqual(
            self.payment.payment_date,
            self.now,
        )

    # TEST 14
    def test_success_marks_invoice_paid(self):

        self.apply_event()

        self.assertEqual(
            self.invoice.status,
            "paid",
        )

    # TEST 15
    def test_success_preserves_active_subscription(self):

        self.apply_event()

        self.assertEqual(
            self.subscription.status,
            "active",
        )

    # TEST 16
    def test_success_recovers_past_due_subscription(self):

        self.subscription.status = "past_due"

        self.apply_event()

        self.assertEqual(
            self.subscription.status,
            "active",
        )

    # TEST 17
    def test_success_preserves_cancelled_subscription(self):

        self.subscription.status = "cancelled"

        self.apply_event()

        self.assertEqual(
            self.subscription.status,
            "cancelled",
        )

    # TEST 18
    def test_success_preserves_paused_subscription(self):

        self.subscription.status = "paused"

        self.apply_event()

        self.assertEqual(
            self.subscription.status,
            "paused",
        )

    # ========================================================
    # PAYMENT FAILURE TESTS
    # ========================================================

    # TEST 19
    def test_failure_updates_payment(self):

        event = self.create_event(
            event_type="payment_failed",
            failure_reason="Insufficient funds",
        )

        self.apply_event(event)

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            self.payment.failure_reason,
            "Insufficient funds",
        )

    # TEST 20
    def test_failure_marks_invoice_failed(self):

        event = self.create_event(
            event_type="payment_failed"
        )

        self.apply_event(event)

        self.assertEqual(
            self.invoice.status,
            "failed",
        )

    # TEST 21
    def test_failure_marks_subscription_past_due(self):

        event = self.create_event(
            event_type="payment_failed"
        )

        self.apply_event(event)

        self.assertEqual(
            self.subscription.status,
            "past_due",
        )

    # TEST 22
    def test_failure_preserves_cancelled_subscription(self):

        self.subscription.status = "cancelled"

        event = self.create_event(
            event_type="payment_failed"
        )

        self.apply_event(event)

        self.assertEqual(
            self.subscription.status,
            "cancelled",
        )

    # ========================================================
    # REFUND TESTS
    # ========================================================

    # TEST 23
    def test_refund_updates_payment(self):

        event = self.prepare_refund()

        self.apply_event(event)

        self.assertEqual(
            self.payment.status,
            "refunded",
        )

        self.assertEqual(
            self.payment.refunded_at,
            self.now,
        )

    # TEST 24
    def test_refund_reopens_invoice(self):

        event = self.prepare_refund()

        self.apply_event(event)

        self.assertEqual(
            self.invoice.status,
            "unpaid",
        )

    # TEST 25
    def test_refund_marks_subscription_past_due(self):

        event = self.prepare_refund()

        self.apply_event(event)

        self.assertEqual(
            self.subscription.status,
            "past_due",
        )

    # TEST 26
    def test_refund_preserves_cancelled_subscription(self):

        event = self.prepare_refund()

        self.subscription.status = "cancelled"

        self.apply_event(event)

        self.assertEqual(
            self.subscription.status,
            "cancelled",
        )

    # TEST 27
    def test_refund_preserves_paused_subscription(self):

        event = self.prepare_refund()

        self.subscription.status = "paused"

        self.apply_event(event)

        self.assertEqual(
            self.subscription.status,
            "paused",
        )

    # TEST 28
    def test_refund_before_payment_rejected(self):

        self.prepare_refund()

        event = self.create_event(
            event_type="payment_refunded",
            event_timestamp=(
                self.payment.payment_date
                - timedelta(seconds=1)
            ),
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            self.apply_event(event)

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 29
    def test_refund_unpaid_invoice_rejected(self):

        event = self.prepare_refund()

        self.invoice.status = "unpaid"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.apply_event(event)

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # ========================================================
    # INVALID PAYMENT EVENT TESTS
    # ========================================================

    # TEST 30
    def test_invalid_payment_transition_rejected(self):

        self.payment.status = "failed"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.apply_event()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 31
    def test_void_invoice_rejected(self):

        self.invoice.status = "void"

        with self.assertRaises(
            HTTPException
        ) as context:

            self.apply_event()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 32
    def test_existing_successful_payment_rejected(self):

        self.db.scalar.return_value = 999

        with self.assertRaises(
            HTTPException
        ) as context:

            self.apply_event()

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # ========================================================
    # AUDIT AND TRANSACTION TESTS
    # ========================================================

    # TEST 33
    def test_payment_and_invoice_audit_created(self):

        with patch(
            f"{SERVICE}.add_payment_audit"
        ) as mock_audit:

            self.apply_event()

        entity_types = [
            call.kwargs["entity_type"]
            for call in mock_audit.call_args_list
        ]

        self.assertIn(
            "payment",
            entity_types,
        )

        self.assertIn(
            "invoice",
            entity_types,
        )

    # TEST 34
    def test_apply_event_does_not_commit(self):

        self.apply_event()

        self.db.commit.assert_not_called()

    # TEST 35
    def test_successful_webhook_transaction(self):

        with patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        ), patch(
            f"{SERVICE}.get_existing_webhook_event",
            return_value=None,
        ), patch(
            f"{SERVICE}.lock_webhook_payment",
            return_value=self.payment,
        ):

            response = process_payment_webhook(
                db=self.db,
                event=self.event,
            )

        self.assertEqual(
            response.status.value,
            "processed",
        )

        self.assertFalse(
            response.duplicate_event
        )

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertEqual(
            self.invoice.status,
            "paid",
        )

        webhook_events = [
            call.args[0]
            for call in self.db.add.call_args_list
            if isinstance(
                call.args[0],
                WebhookEvent,
            )
        ]

        self.assertEqual(
            len(webhook_events),
            1,
        )

        self.assertEqual(
            webhook_events[0].status,
            "processed",
        )

        self.assertIsNotNone(
            webhook_events[0].processed_at
        )

        self.db.commit.assert_called_once()

        self.db.rollback.assert_not_called()

    # TEST 36
    def test_transaction_error_rolls_back(self):

        with patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        ), patch(
            f"{SERVICE}.get_existing_webhook_event",
            return_value=None,
        ), patch(
            f"{SERVICE}.lock_webhook_payment",
            return_value=self.payment,
        ), patch(
            f"{SERVICE}.apply_webhook_event",
            side_effect=RuntimeError(
                "Simulated transaction failure"
            ),
        ):

            with self.assertRaises(
                RuntimeError
            ):

                process_payment_webhook(
                    db=self.db,
                    event=self.event,
                )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

    # TEST 37
    def test_integrity_error_rolls_back(self):

        self.db.flush.side_effect = IntegrityError(
            "INSERT",
            {},
            Exception("Duplicate event"),
        )

        with patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        ), patch(
            f"{SERVICE}.get_existing_webhook_event",
            return_value=None,
        ), patch(
            f"{SERVICE}.lock_webhook_payment",
            return_value=self.payment,
        ):

            with self.assertRaises(
                HTTPException
            ) as context:

                process_payment_webhook(
                    db=self.db,
                    event=self.event,
                )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

    # TEST 38
    def test_missing_payment_rolls_back(self):

        with patch(
            f"{SERVICE}.lock_payment_records",
            return_value=(
                self.invoice,
                self.subscription,
            ),
        ), patch(
            f"{SERVICE}.get_existing_webhook_event",
            return_value=None,
        ), patch(
            f"{SERVICE}.lock_webhook_payment",
            side_effect=HTTPException(
                status_code=404,
                detail="Payment not found",
            ),
        ):

            with self.assertRaises(
                HTTPException
            ) as context:

                process_payment_webhook(
                    db=self.db,
                    event=self.event,
                )

        self.assertEqual(
            context.exception.status_code,
            404,
        )

        self.db.rollback.assert_called_once()

        self.db.commit.assert_not_called()

        self.db.add.assert_not_called()


if __name__ == "__main__":

    unittest.main()