"""
BillFlow - Subscription Billing Management

Mock Payment Gateway

Simulates payment processing and full refunds without
connecting to external financial institutions.

Milestone 2 - Task 3
"""

import random

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Literal
from uuid import uuid4

from app.schemas import PaymentMethod


# ============================================================
# GATEWAY CONFIGURATION
# ============================================================

PAYMENT_SUCCESS_RATE = 0.80

CURRENCY = "INR"

MAX_PAYMENT_AMOUNT = Decimal("9999999999.99")

MONEY_PRECISION = Decimal("0.01")

FAILURE_REASONS = (
    "Simulated insufficient funds",
    "Simulated payment declined",
    "Simulated bank server unavailable",
    "Simulated transaction timeout",
    "Simulated payment authorization failure",
)


# ============================================================
# GATEWAY PAYMENT RESULT
# ============================================================

@dataclass(frozen=True, slots=True)
class GatewayPaymentResult:

    gateway_transaction_id: str

    amount: Decimal

    payment_method: str

    status: Literal["success", "failed"]

    event_type: Literal[
        "payment_success",
        "payment_failed",
    ]

    event_id: str

    event_timestamp: datetime

    currency: str = CURRENCY

    failure_reason: str | None = None

    @property
    def successful(self) -> bool:

        return self.status == "success"


# ============================================================
# GATEWAY REFUND RESULT
# ============================================================

@dataclass(frozen=True, slots=True)
class GatewayRefundResult:

    gateway_transaction_id: str

    refund_reference: str

    amount: Decimal

    event_id: str

    event_timestamp: datetime

    status: Literal["refunded"] = "refunded"

    event_type: Literal[
        "payment_refunded"
    ] = "payment_refunded"

    currency: str = CURRENCY


# ============================================================
# AMOUNT VALIDATION
# ============================================================

def validate_payment_amount(
    amount: Decimal | str | int,
) -> Decimal:

    try:

        amount = Decimal(str(amount))

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ) as error:

        raise ValueError(
            "Invalid payment amount"
        ) from error

    if not amount.is_finite():

        raise ValueError(
            "Payment amount must be finite"
        )

    if amount <= 0:

        raise ValueError(
            "Payment amount must be greater than zero"
        )

    if amount > MAX_PAYMENT_AMOUNT:

        raise ValueError(
            "Payment amount exceeds the supported limit"
        )

    normalized_amount = amount.quantize(
        MONEY_PRECISION
    )

    if normalized_amount != amount:

        raise ValueError(
            "Payment amount cannot contain "
            "more than two decimal places"
        )

    return normalized_amount


# ============================================================
# PAYMENT METHOD VALIDATION
# ============================================================

def validate_payment_method(
    payment_method: PaymentMethod | str,
) -> str:

    try:

        return PaymentMethod(
            payment_method
        ).value

    except (ValueError, TypeError) as error:

        raise ValueError(
            "Unsupported mock payment method"
        ) from error


# ============================================================
# UNIQUE REFERENCE GENERATORS
# ============================================================

def generate_gateway_transaction_id() -> str:

    return f"BF-GW-{uuid4().hex.upper()}"


def generate_webhook_event_id() -> str:

    return f"BF-EVT-{uuid4().hex.upper()}"


def generate_refund_reference() -> str:

    return f"BF-RFD-{uuid4().hex.upper()}"


# ============================================================
# MOCK PAYMENT PROCESSING
# ============================================================

def process_mock_payment(
    amount: Decimal | str | int,
    payment_method: PaymentMethod | str = (
        PaymentMethod.MOCK_CARD
    ),
) -> GatewayPaymentResult:

    """
    Simulate a payment with an 80% success probability
    and a 20% failure probability.

    This function does not modify database records.
    """

    validated_amount = validate_payment_amount(
        amount
    )

    validated_method = validate_payment_method(
        payment_method
    )

    transaction_id = (
        generate_gateway_transaction_id()
    )

    event_id = generate_webhook_event_id()

    event_timestamp = datetime.now(
        timezone.utc
    )

    is_successful = (
        random.random() < PAYMENT_SUCCESS_RATE
    )

    if is_successful:

        return GatewayPaymentResult(
            gateway_transaction_id=transaction_id,

            amount=validated_amount,

            payment_method=validated_method,

            status="success",

            event_type="payment_success",

            event_id=event_id,

            event_timestamp=event_timestamp,
        )

    failure_reason = random.choice(
        FAILURE_REASONS
    )

    return GatewayPaymentResult(
        gateway_transaction_id=transaction_id,

        amount=validated_amount,

        payment_method=validated_method,

        status="failed",

        event_type="payment_failed",

        event_id=event_id,

        event_timestamp=event_timestamp,

        failure_reason=failure_reason,
    )


# ============================================================
# MOCK REFUND PROCESSING
# ============================================================

def process_mock_refund(
    gateway_transaction_id: str,
    amount: Decimal | str | int,
) -> GatewayRefundResult:

    """
    Simulate a full payment refund.

    Refund eligibility and duplicate refund protection
    are handled by the payment service.
    """

    if (
        not isinstance(
            gateway_transaction_id, str
        )
        or not gateway_transaction_id.strip()
    ):

        raise ValueError(
            "Gateway transaction ID is required"
        )

    gateway_transaction_id = (
        gateway_transaction_id.strip()
    )

    if len(gateway_transaction_id) > 100:

        raise ValueError(
            "Invalid gateway transaction ID"
        )

    validated_amount = validate_payment_amount(
        amount
    )

    return GatewayRefundResult(
        gateway_transaction_id=(
            gateway_transaction_id
        ),

        refund_reference=(
            generate_refund_reference()
        ),

        amount=validated_amount,

        event_id=generate_webhook_event_id(),

        event_timestamp=datetime.now(
            timezone.utc
        ),
    )