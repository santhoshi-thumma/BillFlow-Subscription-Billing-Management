"""
BillFlow - Subscription Billing Management

Payment Idempotency Tests
Milestone 2 - Task 3
"""

import unittest

from decimal import Decimal
from unittest.mock import MagicMock

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Payment

from app.schemas import PaymentProcessRequest

from app.services.payment_service import (
    validate_duplicate_request,
    get_existing_payment,
)


class TestPaymentIdempotency(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.payment = Payment(
            id=1,

            invoice_id=1,

            payment_reference="BF-PAY-TEST-001",

            request_id="billflow-test-001",

            gateway_transaction_id="BF-GW-TEST-001",

            amount=Decimal("2122.82"),

            payment_method="mock_upi",

            status="success",
        )

    # TEST 1
    def test_matching_duplicate_request(self):

        request = PaymentProcessRequest(
            invoice_id=1,

            amount="2122.82",

            payment_method="mock_upi",

            request_id="billflow-test-001",
        )

        result = validate_duplicate_request(
            payment=self.payment,
            request=request,
        )

        self.assertIsNone(result)

    # TEST 2
    def test_duplicate_with_different_amount(self):

        request = PaymentProcessRequest(
            invoice_id=1,

            amount="1000.00",

            payment_method="mock_upi",

            request_id="billflow-test-001",
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_duplicate_request(
                payment=self.payment,
                request=request,
            )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 3
    def test_duplicate_with_different_invoice(self):

        request = PaymentProcessRequest(
            invoice_id=2,

            amount="2122.82",

            payment_method="mock_upi",

            request_id="billflow-test-001",
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_duplicate_request(
                payment=self.payment,
                request=request,
            )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 4
    def test_duplicate_with_different_method(self):

        request = PaymentProcessRequest(
            invoice_id=1,

            amount="2122.82",

            payment_method="mock_card",

            request_id="billflow-test-001",
        )

        with self.assertRaises(
            HTTPException
        ) as context:

            validate_duplicate_request(
                payment=self.payment,
                request=request,
            )

        self.assertEqual(
            context.exception.status_code,
            409,
        )

    # TEST 5
    def test_new_request_identifier(self):

        self.db.scalar.return_value = None

        result = get_existing_payment(
            db=self.db,

            request_id="billflow-new-001",
        )

        self.assertIsNone(result)

        self.db.scalar.assert_called_once()

    # TEST 6
    def test_existing_request_identifier(self):

        self.db.scalar.return_value = (
            self.payment
        )

        result = get_existing_payment(
            db=self.db,

            request_id="billflow-test-001",
        )

        self.assertIsNotNone(result)

        self.assertEqual(result.id, 1)

        self.assertEqual(
            result.request_id,
            "billflow-test-001",
        )

        self.db.scalar.assert_called_once()


if __name__ == "__main__":

    unittest.main()