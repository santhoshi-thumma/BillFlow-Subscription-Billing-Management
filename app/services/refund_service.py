
"""
BillFlow - Subscription Billing Management

Transactional Refund Processing Service

Milestone 2 - Task 3
"""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    Payment,
    Refund,
    Subscription,
    WebhookEvent,
)

from app.schemas import (
    PaymentRefundRequest,
    PaymentRefundResponse,
    WebhookEventRequest,
)

from app.services.mock_payment_gateway import (
    process_mock_refund,
)

from app.services.payment_service import (
    lock_payment_records,
    add_payment_audit,
)

from app.services.payment_management_service import (
    build_payment_details_response,
)

from app.services.webhook_service import (
    apply_webhook_event,
    validate_webhook_payment,
)


# ============================================================
# REFUND REQUEST IDENTIFIER
# ============================================================

def generate_refund_request_id() -> str:

    return f"BF-REF-{uuid4().hex.upper()}"


# ============================================================
# LOCK REFUND RECORDS
# ============================================================

def lock_refund_records(
    db: Session,
    payment_id: int,
) -> tuple[Payment, Invoice, Subscription]:

    if payment_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Payment ID must be greater than zero",
        )

    invoice_id = db.scalar(
        select(Payment.invoice_id)
        .where(Payment.id == payment_id)
    )

    if invoice_id is None:

        raise HTTPException(
            status_code=404,
            detail="Payment not found",
        )

    # Maintain the existing database locking order:
    # Subscription -> Invoice -> Payment

    invoice, subscription = lock_payment_records(
        db=db,
        invoice_id=invoice_id,
    )

    payment = db.scalar(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
        .execution_options(
            populate_existing=True
        )
    )

    if payment is None:

        raise HTTPException(
            status_code=404,
            detail="Payment not found",
        )

    if payment.invoice_id != invoice.id:

        raise HTTPException(
            status_code=409,
            detail="Payment invoice changed",
        )

    return payment, invoice, subscription


# ============================================================
# REFUND ELIGIBILITY VALIDATION
# ============================================================

def validate_refund_eligibility(
    payment: Payment,
    invoice: Invoice,
) -> None:

    if payment.status == "refunded":

        raise HTTPException(
            status_code=409,
            detail="Payment has already been refunded",
        )

    if payment.status != "success":

        raise HTTPException(
            status_code=409,
            detail="Only successful payments can be refunded",
        )

    if invoice.status != "paid":

        raise HTTPException(
            status_code=409,
            detail="Only paid invoices can be refunded",
        )

    if payment.refunded_at is not None:

        raise HTTPException(
            status_code=409,
            detail="Refund timestamp already exists",
        )

    if not payment.gateway_transaction_id:

        raise HTTPException(
            status_code=409,
            detail="Gateway transaction identifier is missing",
        )

    if payment.payment_date is None:

        raise HTTPException(
            status_code=409,
            detail="Original payment timestamp is missing",
        )

    if payment.amount != invoice.total_amount:

        raise HTTPException(
            status_code=409,
            detail="Payment and invoice amounts do not match",
        )


# ============================================================
# REFUND REASON VALIDATION
# ============================================================

def normalize_refund_reason(
    reason: str,
) -> str:

    normalized_reason = reason.strip()

    if not 3 <= len(normalized_reason) <= 255:

        raise HTTPException(
            status_code=422,
            detail="Refund reason must contain 3 to 255 characters",
        )

    return normalized_reason


# ============================================================
# REFUND RESPONSE BUILDER
# ============================================================

def build_refund_response(
    payment: Payment,
    invoice: Invoice,
    subscription: Subscription,
    refund_reference: str,
    refund_request_id: str,
    refund_reason: str,
    webhook_event_id: str,
    duplicate_request: bool = False,
) -> PaymentRefundResponse:

    if payment.refunded_at is None:

        raise HTTPException(
            status_code=409,
            detail="Refund timestamp is unavailable",
        )

    message = (
        "Existing refund returned. No duplicate refund created."
        if duplicate_request
        else "Payment refunded successfully"
    )

    return PaymentRefundResponse(
        message=message,

        payment=build_payment_details_response(
            payment=payment,
            invoice=invoice,
        ),

        refund_reference=refund_reference,

        refund_request_id=refund_request_id,

        refund_amount=payment.amount,

        refund_reason=refund_reason,

        refunded_at=payment.refunded_at,

        invoice_status=invoice.status,

        subscription_status=subscription.status,

        webhook_event_id=webhook_event_id,

        duplicate_request=duplicate_request,

        currency="INR",
    )


# ============================================================
# REFUND IDEMPOTENCY HELPERS
# ============================================================

def get_existing_refund(
    db: Session,
    request_id: str,
) -> Refund | None:

    return db.scalar(
        select(Refund)
        .where(
            Refund.request_id == request_id
        )
    )


def validate_duplicate_refund(
    refund: Refund,
    payment_id: int,
    refund_reason: str,
    performed_by: str,
) -> None:

    if (
        refund.payment_id != payment_id

        or refund.reason != refund_reason

        or refund.performed_by != performed_by
    ):

        raise HTTPException(
            status_code=409,
            detail=(
                "Refund request identifier is already "
                "associated with different refund details"
            ),
        )


def get_refund_by_payment(
    db: Session,
    payment_id: int,
) -> Refund | None:

    return db.scalar(
        select(Refund)
        .where(
            Refund.payment_id == payment_id
        )
    )

# ============================================================
# MAIN TRANSACTIONAL REFUND SERVICE
# ============================================================

def process_refund(
    db: Session,
    payment_id: int,
    request: PaymentRefundRequest,
    performed_by: str,
) -> PaymentRefundResponse:

    try:

        # STEP 1: Normalize refund request.

        refund_reason = normalize_refund_reason(
            request.reason
        )

        refund_request_id = (
            request.request_id
            or generate_refund_request_id()
        )

        # STEP 2: Lock relevant financial records.

        payment, invoice, subscription = (
            lock_refund_records(
                db=db,
                payment_id=payment_id,
            )
        )


        # STEP 3: Check persistent refund idempotency.

        existing_refund = get_existing_refund(
            db=db,
            request_id=refund_request_id,
        )

        if existing_refund is not None:

            validate_duplicate_refund(
                refund=existing_refund,
                payment_id=payment.id,
                refund_reason=refund_reason,
                performed_by=performed_by,
            )

            if (
                payment.status != "refunded"
                or payment.refunded_at is None
                or existing_refund.amount != payment.amount
            ):

                raise HTTPException(
                    status_code=409,
                    detail="Existing refund state is inconsistent",
                )

            response = build_refund_response(
                payment=payment,

                invoice=invoice,

                subscription=subscription,

                refund_reference=(
                    existing_refund.refund_reference
                ),

                refund_request_id=(
                    existing_refund.request_id
                ),

                refund_reason=(
                    existing_refund.reason
                ),

                webhook_event_id=(
                    existing_refund.webhook_event_id
                ),

                duplicate_request=True,
            )

            db.commit()

            return response

        # Prevent a second refund with a new request ID.

        previous_refund = get_refund_by_payment(
            db=db,
            payment_id=payment.id,
        )

        if previous_refund is not None:

            raise HTTPException(
                status_code=409,
                detail="Payment has already been refunded",
            )

        # Validate new refund eligibility.

        validate_refund_eligibility(
            payment=payment,
            invoice=invoice,
        )


        # STEP 4: Execute mock refund gateway.

        gateway_result = process_mock_refund(
            gateway_transaction_id=(
                payment.gateway_transaction_id
            ),
            amount=payment.amount,
        )

        # STEP 5: Prepare webhook event.

        event = WebhookEventRequest(
            event_id=gateway_result.event_id,

            event_type="payment_refunded",

            payment_reference=(
                payment.payment_reference
            ),

            gateway_transaction_id=(
                gateway_result.gateway_transaction_id
            ),

            invoice_id=invoice.id,

            amount=gateway_result.amount,

            currency="INR",

            failure_reason=None,

            event_timestamp=(
                gateway_result.event_timestamp
            ),
        )

        # STEP 6: Validate gateway transaction.

        validate_webhook_payment(
            payment=payment,
            invoice=invoice,
            event=event,
        )

        # STEP 7: Store webhook event.

        webhook_event = WebhookEvent(
            event_id=event.event_id,

            payment_id=payment.id,

            event_type=event.event_type.value,

            payload=event.model_dump(
                mode="json"
            ),

            status="pending",
        )

        db.add(webhook_event)

        db.flush()

        # STEP 8: Reuse existing webhook logic.
        #
        # Updates payment, invoice, subscription
        # and their corresponding audit records.

        apply_webhook_event(
            db=db,

            payment=payment,

            invoice=invoice,

            subscription=subscription,

            event=event,

            performed_by=performed_by,
        )

        # STEP 9: Mark webhook as processed.

        webhook_event.status = "processed"

        webhook_event.processed_at = (
            datetime.now(timezone.utc)
        )

        # Persist refund metadata and idempotency key.

        refund_record = Refund(

            payment_id=payment.id,

            request_id=refund_request_id,

            refund_reference=(
                gateway_result.refund_reference
            ),

            webhook_event_id=event.event_id,

            amount=payment.amount,

            reason=refund_reason,

            performed_by=performed_by,

            refunded_at=payment.refunded_at,
        )

        db.add(refund_record)

        # STEP 10: Store refund-specific metadata.

        add_payment_audit(
            db=db,

            entity_type="payment",

            entity_id=payment.id,

            action="refund_completed",

            performed_by=performed_by,

            old_value={
                "status": "success",
            },

            new_value={
                "status": "refunded",

                "refund_reference": (
                    gateway_result.refund_reference
                ),

                "refund_request_id": (
                    refund_request_id
                ),

                "refund_reason": refund_reason,

                "refund_amount": str(
                    payment.amount
                ),

                "currency": "INR",

                "invoice_id": invoice.id,

                "subscription_id": subscription.id,

                "webhook_event_id": event.event_id,

                "refunded_at": (
                    payment.refunded_at.isoformat()
                ),
            },
        )

        # STEP 11: Flush and refresh.

        db.flush()

        db.refresh(payment)

        # STEP 12: Build response.

        response = build_refund_response(
            payment=payment,

            invoice=invoice,

            subscription=subscription,

            refund_reference=(
                gateway_result.refund_reference
            ),

            refund_request_id=refund_request_id,

            refund_reason=refund_reason,

            webhook_event_id=event.event_id,
        )

        # STEP 13: Commit all changes together.

        db.commit()

        return response

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Refund conflicts with an existing "
                "database transaction"
            ),
        ) from error

    except Exception:

        db.rollback()

        raise
