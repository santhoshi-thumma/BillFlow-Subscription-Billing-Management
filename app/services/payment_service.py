"""
BillFlow - Subscription Billing Management

Transactional Payment Processing Service

Milestone 2 - Task 3
"""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Invoice,
    Payment,
    Subscription,
    WebhookEvent,
)

from app.schemas import (
    PaymentProcessRequest,
    PaymentProcessResponse,
    PaymentResponse,
    InvoiceStatus,
)

from app.services.mock_payment_gateway import (
    process_mock_payment,
)

from app.services.subscription_service import (
    is_valid_transition,
)


# ============================================================
# PAYMENT CONFIGURATION
# ============================================================

PAYABLE_INVOICE_STATUSES = {
    "unpaid",
    "failed",
}


# ============================================================
# PAYMENT REFERENCE GENERATOR
# ============================================================

def generate_payment_reference() -> str:

    return f"BF-PAY-{uuid4().hex.upper()}"


# ============================================================
# AUDIT LOG HELPER
# ============================================================

def add_payment_audit(
    db: Session,
    entity_type: str,
    entity_id: int,
    action: str,
    performed_by: str,
    old_value: dict | None = None,
    new_value: dict | None = None,
) -> None:

    audit_log = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        performed_by=performed_by,
    )

    db.add(audit_log)


# ============================================================
# LOCK SUBSCRIPTION AND INVOICE
# ============================================================

def lock_payment_records(
    db: Session,
    invoice_id: int,
) -> tuple[Invoice, Subscription]:

    subscription_id = db.scalar(
        select(Invoice.subscription_id)
        .where(Invoice.id == invoice_id)
    )

    if subscription_id is None:

        raise HTTPException(
            status_code=404,
            detail="Invoice not found",
        )

    # Lock subscription first to maintain
    # consistent locking order.
    subscription = db.scalar(
        select(Subscription)
        .where(
            Subscription.id == subscription_id
        )
        .with_for_update()
        .execution_options(
            populate_existing=True
        )
    )

    if subscription is None:

        raise HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

    # Lock invoice before processing payment.
    invoice = db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .with_for_update()
        .execution_options(
            populate_existing=True
        )
    )

    if invoice is None:

        raise HTTPException(
            status_code=404,
            detail="Invoice not found",
        )

    if invoice.subscription_id != subscription.id:

        raise HTTPException(
            status_code=409,
            detail="Invoice subscription changed",
        )

    return invoice, subscription


# ============================================================
# PAYMENT ELIGIBILITY VALIDATION
# ============================================================

def validate_invoice_payment(
    db: Session,
    invoice: Invoice,
    amount: Decimal,
) -> None:

    if invoice.status == "paid":

        raise HTTPException(
            status_code=409,
            detail="Invoice is already paid",
        )

    if invoice.status not in PAYABLE_INVOICE_STATUSES:

        raise HTTPException(
            status_code=409,
            detail=(
                f"Payment is not allowed for "
                f"invoice status: {invoice.status}"
            ),
        )

    if amount != invoice.total_amount:

        raise HTTPException(
            status_code=422,
            detail=(
                f"Payment amount must match "
                f"invoice total: "
                f"{invoice.total_amount:.2f}"
            ),
        )

    existing_success = db.scalar(
        select(Payment.id)
        .where(
            Payment.invoice_id == invoice.id,
            Payment.status == "success",
        )
        .limit(1)
    )

    if existing_success is not None:

        raise HTTPException(
            status_code=409,
            detail=(
                "A successful payment already "
                "exists for this invoice"
            ),
        )

    existing_pending = db.scalar(
        select(Payment.id)
        .where(
            Payment.invoice_id == invoice.id,
            Payment.status == "pending",
        )
        .limit(1)
    )

    if existing_pending is not None:

        raise HTTPException(
            status_code=409,
            detail=(
                "A payment is already pending "
                "for this invoice"
            ),
        )


# ============================================================
# SUBSCRIPTION STATUS MANAGEMENT
# ============================================================

def update_subscription_after_payment(
    db: Session,
    subscription: Subscription,
    payment: Payment,
    invoice: Invoice,
    performed_by: str,
    event_timestamp: datetime,
) -> None:

    old_status = subscription.status

    target_status = None

    if (
        payment.status == "failed"
        and old_status == "active"
    ):

        target_status = "past_due"

    elif (
        payment.status == "success"
        and old_status == "past_due"
    ):

        # Do not reactivate a subscription if
        # another outstanding invoice exists.
        other_outstanding_invoice = db.scalar(
            select(Invoice.id)
            .where(
                Invoice.subscription_id
                == subscription.id,

                Invoice.id != invoice.id,

                Invoice.status.in_(
                    ["unpaid", "failed"]
                ),
            )
            .limit(1)
        )

        if other_outstanding_invoice is None:

            target_status = "active"

    if target_status is None:

        return

    if not is_valid_transition(
        old_status,
        target_status,
    ):

        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid subscription transition: "
                f"{old_status} -> {target_status}"
            ),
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
            "changed_at": (
                event_timestamp.isoformat()
            ),
        },
    )


# ============================================================
# PAYMENT RESPONSE BUILDER
# ============================================================

def build_payment_response(
    payment: Payment,
    invoice: Invoice,
    subscription: Subscription,
    webhook_event_id: str | None = None,
    duplicate_request: bool = False,
) -> PaymentProcessResponse:

    if duplicate_request:

        message = (
            "Existing payment returned. "
            "No duplicate transaction created."
        )

    elif payment.status == "success":

        message = (
            "Payment processed successfully"
        )

    elif payment.status == "failed":

        message = (
            "Payment failed. You may retry "
            "using a new request identifier."
        )

    else:

        message = (
            f"Payment status: {payment.status}"
        )

    return PaymentProcessResponse(
        message=message,

        payment=PaymentResponse.model_validate(
            payment
        ),

        invoice_status=InvoiceStatus(
            invoice.status
        ),

        subscription_status=subscription.status,

        webhook_event_id=webhook_event_id,

        duplicate_request=duplicate_request,

        currency="INR",
    )


# ============================================================
# DUPLICATE REQUEST PROTECTION
# ============================================================

def get_existing_payment(
    db: Session,
    request_id: str,
) -> Payment | None:

    return db.scalar(
        select(Payment)
        .where(
            Payment.request_id == request_id
        )
    )


def validate_duplicate_request(
    payment: Payment,
    request: PaymentProcessRequest,
) -> None:

    if (
        payment.invoice_id != request.invoice_id

        or payment.amount != request.amount

        or payment.payment_method
        != request.payment_method.value
    ):

        raise HTTPException(
            status_code=409,
            detail=(
                "Request identifier is already "
                "associated with different "
                "payment details"
            ),
        )


# ============================================================
# MAIN TRANSACTIONAL PAYMENT SERVICE
# ============================================================

def process_payment(
    db: Session,
    request: PaymentProcessRequest,
    performed_by: str,
) -> PaymentProcessResponse:

    request_id = (
        request.request_id
        or uuid4().hex
    )

    try:

        # STEP 1: Lock relevant records.
        invoice, subscription = (
            lock_payment_records(
                db=db,
                invoice_id=request.invoice_id,
            )
        )

        # STEP 2: Check duplicate requests.
        existing_payment = get_existing_payment(
            db=db,
            request_id=request_id,
        )

        if existing_payment is not None:

            validate_duplicate_request(
                payment=existing_payment,
                request=request,
            )

            existing_event_id = db.scalar(
                select(WebhookEvent.event_id)
                .where(
                    WebhookEvent.payment_id
                    == existing_payment.id,

                    WebhookEvent.event_type.in_(
                        [
                            "payment_success",
                            "payment_failed",
                        ]
                    ),
                )
                .order_by(WebhookEvent.id.asc())
                .limit(1)
            )

            response = build_payment_response(
                payment=existing_payment,
                invoice=invoice,
                subscription=subscription,
                webhook_event_id=existing_event_id,
                duplicate_request=True,
            )

            db.commit()

            return response

        # STEP 3: Validate invoice eligibility.
        validate_invoice_payment(
            db=db,
            invoice=invoice,
            amount=request.amount,
        )

        # STEP 4: Create pending payment.
        payment = Payment(
            invoice_id=invoice.id,

            payment_reference=(
                generate_payment_reference()
            ),

            request_id=request_id,

            amount=request.amount,

            payment_method=(
                request.payment_method.value
            ),

            status="pending",
        )

        db.add(payment)

        db.flush()

        # STEP 5: Execute mock gateway.
        gateway_result = process_mock_payment(
            amount=request.amount,

            payment_method=(
                request.payment_method
            ),
        )

        old_invoice_status = invoice.status

        # STEP 6: Update payment record.
        payment.gateway_transaction_id = (
            gateway_result.gateway_transaction_id
        )

        payment.status = gateway_result.status

        payment.failure_reason = (
            gateway_result.failure_reason
        )

        payment.payment_date = (
            gateway_result.event_timestamp
        )

        # STEP 7: Update invoice status.
        if gateway_result.successful:

            invoice.status = "paid"

        else:

            invoice.status = "failed"

        # STEP 8: Update subscription status.
        update_subscription_after_payment(
            db=db,

            subscription=subscription,

            payment=payment,

            invoice=invoice,

            performed_by=performed_by,

            event_timestamp=(
                gateway_result.event_timestamp
            ),
        )

        # STEP 9: Prepare webhook payload.
        webhook_payload = {
            "event_id": gateway_result.event_id,

            "event_type": gateway_result.event_type,

            "payment_reference": (
                payment.payment_reference
            ),

            "gateway_transaction_id": (
                gateway_result.gateway_transaction_id
            ),

            "invoice_id": invoice.id,

            "amount": str(payment.amount),

            "currency": "INR",

            "failure_reason": (
                gateway_result.failure_reason
            ),

            "event_timestamp": (
                gateway_result.event_timestamp
                .isoformat()
            ),
        }

        # STEP 10: Store internally processed event.
        webhook_event = WebhookEvent(
            event_id=gateway_result.event_id,

            payment_id=payment.id,

            event_type=gateway_result.event_type,

            payload=webhook_payload,

            status="processed",

            processed_at=datetime.now(
                timezone.utc
            ),
        )

        db.add(webhook_event)

        # STEP 11: Create payment audit record.
        add_payment_audit(
            db=db,

            entity_type="payment",

            entity_id=payment.id,

            action=gateway_result.event_type,

            performed_by=performed_by,

            old_value={
                "status": "pending",
            },

            new_value={
                "status": payment.status,

                "invoice_id": invoice.id,

                "subscription_id": subscription.id,

                "amount": str(payment.amount),

                "currency": "INR",

                "payment_reference": (
                    payment.payment_reference
                ),

                "gateway_transaction_id": (
                    payment.gateway_transaction_id
                ),

                "request_id": request_id,

                "webhook_event_id": (
                    gateway_result.event_id
                ),

                "failure_reason": (
                    payment.failure_reason
                ),
            },
        )

        # STEP 12: Audit invoice status changes.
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

                    "payment_reference": (
                        payment.payment_reference
                    ),
                },
            )

        # STEP 13: Flush and build response.
        db.flush()

        db.refresh(payment)

        response = build_payment_response(
            payment=payment,

            invoice=invoice,

            subscription=subscription,

            webhook_event_id=(
                gateway_result.event_id
            ),
        )

        # STEP 14: Commit all changes together.
        db.commit()

        return response

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Payment conflicts with an existing "
                "transaction. Retry using the same "
                "request identifier."
            ),
        ) from error

    except Exception:

        db.rollback()

        raise