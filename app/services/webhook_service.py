"""
BillFlow - Subscription Billing Management

Transactional Webhook Processing Service

Milestone 2 - Task 3
"""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    Payment,
    Subscription,
    WebhookEvent,
)

from app.schemas import (
    WebhookEventRequest,
    WebhookProcessingResponse,
)

from app.services.payment_service import (
    lock_payment_records,
    add_payment_audit,
    update_subscription_after_payment,
)

from app.services.subscription_service import (
    is_valid_transition,
)


# ============================================================
# WEBHOOK EVENT CONFIGURATION
# ============================================================

EVENT_STATUS_MAPPING = {
    "payment_success": "success",
    "payment_failed": "failed",
    "payment_refunded": "refunded",
}


ALLOWED_PAYMENT_TRANSITIONS = {
    "pending": {"success", "failed"},
    "success": {"refunded"},
    "failed": set(),
    "refunded": set(),
}


WEBHOOK_SYSTEM_ACTOR = "webhook@billflow.local"


# ============================================================
# PAYMENT STATE VALIDATION
# ============================================================

def is_valid_payment_transition(
    current_status: str,
    target_status: str,
) -> bool:

    return target_status in (
        ALLOWED_PAYMENT_TRANSITIONS.get(
            current_status,
            set(),
        )
    )


# ============================================================
# EXISTING WEBHOOK EVENT LOOKUP
# ============================================================

def get_existing_webhook_event(
    db: Session,
    event_id: str,
) -> WebhookEvent | None:

    return db.scalar(
        select(WebhookEvent)
        .where(
            WebhookEvent.event_id == event_id
        )
    )


# ============================================================
# DUPLICATE WEBHOOK VALIDATION
# ============================================================

def validate_duplicate_webhook(
    existing_event: WebhookEvent,
    event: WebhookEventRequest,
) -> None:

    existing_payload = (
        WebhookEventRequest.model_validate(
            existing_event.payload
        )
    )

    if existing_payload != event:

        raise HTTPException(
            status_code=409,
            detail=(
                "Webhook event identifier is "
                "associated with a different payload"
            ),
        )

    if existing_event.status != "processed":

        raise HTTPException(
            status_code=409,
            detail=(
                "Existing webhook event is "
                "not in processed state"
            ),
        )


# ============================================================
# LOCK PAYMENT RECORD
# ============================================================

def lock_webhook_payment(
    db: Session,
    event: WebhookEventRequest,
) -> Payment:

    payment = db.scalar(
        select(Payment)
        .where(
            Payment.payment_reference
            == event.payment_reference
        )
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

    return payment


# ============================================================
# VALIDATE WEBHOOK TRANSACTION DETAILS
# ============================================================

def validate_webhook_payment(
    payment: Payment,
    invoice: Invoice,
    event: WebhookEventRequest,
) -> None:

    if payment.invoice_id != event.invoice_id:

        raise HTTPException(
            status_code=409,
            detail="Webhook invoice mismatch",
        )

    if invoice.id != event.invoice_id:

        raise HTTPException(
            status_code=409,
            detail="Invoice identifier mismatch",
        )

    if (
        payment.gateway_transaction_id
        != event.gateway_transaction_id
    ):

        raise HTTPException(
            status_code=409,
            detail="Gateway transaction mismatch",
        )

    if payment.amount != event.amount:

        raise HTTPException(
            status_code=422,
            detail="Webhook payment amount mismatch",
        )

    if invoice.total_amount != event.amount:

        raise HTTPException(
            status_code=422,
            detail="Webhook invoice amount mismatch",
        )

    if event.currency != "INR":

        raise HTTPException(
            status_code=422,
            detail="Unsupported payment currency",
        )

    if (
        event.event_timestamp.tzinfo is None
        or event.event_timestamp.utcoffset() is None
    ):

        raise HTTPException(
            status_code=422,
            detail=(
                "Webhook event timestamp must "
                "include timezone information"
            ),
        )


# ============================================================
# APPLY REFUND SUBSCRIPTION POLICY
# ============================================================

def update_subscription_after_refund(
    db: Session,
    subscription: Subscription,
    invoice: Invoice,
    payment: Payment,
    performed_by: str,
    event_timestamp: datetime,
) -> None:

    old_status = subscription.status

    if old_status != "active":

        return

    target_status = "past_due"

    if not is_valid_transition(
        old_status,
        target_status,
    ):

        raise HTTPException(
            status_code=409,
            detail="Invalid refund subscription transition",
        )

    subscription.status = target_status

    subscription.status_changed_at = (
        event_timestamp
    )

    add_payment_audit(
        db=db,
        entity_type="subscription",
        entity_id=subscription.id,
        action="status_changed",
        performed_by=performed_by,
        old_value={
            "status": old_status,
        },
        new_value={
            "status": target_status,
            "payment_id": payment.id,
            "invoice_id": invoice.id,
            "reason": "payment_refunded",
            "changed_at": (
                event_timestamp.isoformat()
            ),
        },
    )


# ============================================================
# APPLY PAYMENT EVENT
# ============================================================

def apply_webhook_event(
    db: Session,
    payment: Payment,
    invoice: Invoice,
    subscription: Subscription,
    event: WebhookEventRequest,
    performed_by: str,
) -> None:

    event_type = event.event_type.value

    target_status = EVENT_STATUS_MAPPING[
        event_type
    ]

    old_payment_status = payment.status

    old_invoice_status = invoice.status

    event_timestamp = (
        event.event_timestamp.astimezone(
            timezone.utc
        )
    )

    if not is_valid_payment_transition(
        old_payment_status,
        target_status,
    ):

        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid payment transition: "
                f"{old_payment_status} -> "
                f"{target_status}"
            ),
        )

    if target_status in {"success", "failed"}:

        if invoice.status not in {
            "unpaid",
            "failed",
        }:

            raise HTTPException(
                status_code=409,
                detail=(
                    "Invoice is not eligible "
                    "for payment processing"
                ),
            )

        existing_success = db.scalar(
            select(Payment.id)
            .where(
                Payment.invoice_id == invoice.id,
                Payment.id != payment.id,
                Payment.status == "success",
            )
            .limit(1)
        )

        if existing_success is not None:

            raise HTTPException(
                status_code=409,
                detail=(
                    "Another successful payment "
                    "already exists"
                ),
            )

    if target_status == "success":

        payment.status = "success"

        payment.failure_reason = None

        payment.payment_date = event_timestamp

        invoice.status = "paid"

    elif target_status == "failed":

        payment.status = "failed"

        payment.failure_reason = (
            event.failure_reason
            or "Mock payment failed"
        )

        payment.payment_date = event_timestamp

        invoice.status = "failed"

    elif target_status == "refunded":

        if invoice.status != "paid":

            raise HTTPException(
                status_code=409,
                detail="Only paid invoices can be refunded",
            )

        if (
            payment.payment_date is None
            or event_timestamp < payment.payment_date
        ):

            raise HTTPException(
                status_code=409,
                detail="Invalid refund event timestamp",
            )

        payment.status = "refunded"

        payment.refunded_at = event_timestamp

        invoice.status = "unpaid"

    # Update subscription status.

    if target_status == "refunded":

        update_subscription_after_refund(
            db=db,
            subscription=subscription,
            invoice=invoice,
            payment=payment,
            performed_by=performed_by,
            event_timestamp=datetime.now(
                timezone.utc
            ),
        )

    else:

        update_subscription_after_payment(
            db=db,
            subscription=subscription,
            payment=payment,
            invoice=invoice,
            performed_by=performed_by,
            event_timestamp=datetime.now(
                timezone.utc
            ),
        )

    # Record payment audit history.

    add_payment_audit(
        db=db,
        entity_type="payment",
        entity_id=payment.id,
        action=event_type,
        performed_by=performed_by,
        old_value={
            "status": old_payment_status,
        },
        new_value={
            "status": payment.status,
            "invoice_id": invoice.id,
            "subscription_id": subscription.id,
            "amount": str(payment.amount),
            "currency": "INR",
            "webhook_event_id": event.event_id,
            "gateway_transaction_id": (
                payment.gateway_transaction_id
            ),
        },
    )

    # Record invoice audit history.

    if old_invoice_status != invoice.status:

        add_payment_audit(
            db=db,
            entity_type="invoice",
            entity_id=invoice.id,
            action="payment_status_changed",
            performed_by=performed_by,
            old_value={
                "status": old_invoice_status,
            },
            new_value={
                "status": invoice.status,
                "payment_id": payment.id,
                "webhook_event_id": event.event_id,
            },
        )


# ============================================================
# MAIN TRANSACTIONAL WEBHOOK PROCESSOR
# ============================================================

def process_payment_webhook(
    db: Session,
    event: WebhookEventRequest,
    performed_by: str = WEBHOOK_SYSTEM_ACTOR,
) -> WebhookProcessingResponse:

    try:

        # STEP 1: Lock subscription and invoice.

        invoice, subscription = (
            lock_payment_records(
                db=db,
                invoice_id=event.invoice_id,
            )
        )

        # STEP 2: Check existing event.

        existing_event = (
            get_existing_webhook_event(
                db=db,
                event_id=event.event_id,
            )
        )

        if existing_event is not None:

            validate_duplicate_webhook(
                existing_event=existing_event,
                event=event,
            )

            response = WebhookProcessingResponse(
                message=(
                    "Webhook event already processed"
                ),
                event_id=event.event_id,
                status="processed",
                duplicate_event=True,
            )

            db.commit()

            return response
        # New refunds must originate from the
        # dedicated transactional refund service.

        if event.event_type.value == "payment_refunded":

            raise HTTPException(
                status_code=409,
                detail=(
                    "New refunds must be initiated "
                    "through the refund management API"
                ),
            )
        # STEP 3: Lock payment record.

        payment = lock_webhook_payment(
            db=db,
            event=event,
        )

        # STEP 4: Validate transaction details.

        validate_webhook_payment(
            payment=payment,
            invoice=invoice,
            event=event,
        )

        # STEP 5: Create pending webhook event.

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

        # STEP 6: Apply payment event.

        apply_webhook_event(
            db=db,
            payment=payment,
            invoice=invoice,
            subscription=subscription,
            event=event,
            performed_by=performed_by,
        )

        # STEP 7: Mark event as processed.

        webhook_event.status = "processed"

        webhook_event.processed_at = (
            datetime.now(timezone.utc)
        )

        # STEP 8: Flush database changes.

        db.flush()

        response = WebhookProcessingResponse(
            message="Webhook processed successfully",
            event_id=event.event_id,
            status="processed",
            duplicate_event=False,
        )

        # STEP 9: Commit all changes together.

        db.commit()

        return response

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Webhook conflicts with an "
                "existing database transaction"
            ),
        ) from error

    except Exception:

        db.rollback()

        raise