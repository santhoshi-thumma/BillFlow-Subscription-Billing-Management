"""
BillFlow - Subscription Billing Management

Refund History Service
Milestone 3 - Task 2
"""

from datetime import date, datetime, time, timezone

from fastapi import HTTPException

from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.models import Refund, Payment, Invoice

from app.schemas import RefundHistoryResponse

from app.services.payment_management_service import (
    validate_payment_history_filters,
    build_payment_search_pattern,
)


# ============================================================
# REFUND HISTORY
# ============================================================

def list_refunds(
    db: Session,
    search: str | None = None,
    customer_id: int | None = None,
    invoice_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[RefundHistoryResponse]:

    # Validate pagination and date range

    validate_payment_history_filters(
        skip=skip,
        limit=limit,
        from_date=from_date,
        to_date=to_date,
    )

    # Validate customer ID

    if customer_id is not None and customer_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Customer ID must be greater than zero",
        )

    # Validate invoice ID

    if invoice_id is not None and invoice_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Invoice ID must be greater than zero",
        )

    # Join refund, payment and invoice records

    statement = (
        select(Refund, Payment, Invoice)
        .join(
            Payment,
            Refund.payment_id == Payment.id,
        )
        .join(
            Invoice,
            Payment.invoice_id == Invoice.id,
        )
    )

    # Search refund history

    pattern = build_payment_search_pattern(search) if search else None

    if pattern:

        statement = statement.where(
            or_(
                Refund.refund_reference.ilike(
                    pattern, escape="\\"
                ),
                Refund.request_id.ilike(
                    pattern, escape="\\"
                ),
                Payment.payment_reference.ilike(
                    pattern, escape="\\"
                ),
                Invoice.invoice_number.ilike(
                    pattern, escape="\\"
                ),
                Invoice.customer_name.ilike(
                    pattern, escape="\\"
                ),
                Invoice.customer_email.ilike(
                    pattern, escape="\\"
                ),
                Invoice.plan_name.ilike(
                    pattern, escape="\\"
                ),
                Refund.reason.ilike(
                    pattern, escape="\\"
                ),
                Refund.performed_by.ilike(
                    pattern, escape="\\"
                ),
            )
        )

    # Customer filter

    if customer_id is not None:

        statement = statement.where(
            Invoice.customer_id == customer_id
        )

    # Invoice filter

    if invoice_id is not None:

        statement = statement.where(
            Invoice.id == invoice_id
        )

    # Refund date range filter

    if from_date is not None:

        start_datetime = datetime.combine(
            from_date,
            time.min,
            tzinfo=timezone.utc,
        )

        statement = statement.where(
            Refund.refunded_at >= start_datetime
        )

    if to_date is not None:

        end_datetime = datetime.combine(
            to_date,
            time.max,
            tzinfo=timezone.utc,
        )

        statement = statement.where(
            Refund.refunded_at <= end_datetime
        )

    # Latest refunds first

    statement = (
        statement
        .order_by(
            Refund.refunded_at.desc(),
            Refund.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    # Execute database query

    rows = db.execute(statement).all()

    refunds = []

    # Construct refund history responses

    for refund, payment, invoice in rows:

        refunds.append(
            RefundHistoryResponse(
                id=refund.id,
                payment_id=payment.id,
                invoice_id=invoice.id,
                invoice_number=invoice.invoice_number,
                customer_id=invoice.customer_id,
                customer_name=invoice.customer_name,
                customer_email=invoice.customer_email,
                subscription_id=invoice.subscription_id,
                plan_name=invoice.plan_name,
                payment_reference=payment.payment_reference,
                refund_reference=refund.refund_reference,
                request_id=refund.request_id,
                webhook_event_id=refund.webhook_event_id,
                amount=refund.amount,
                reason=refund.reason,
                performed_by=refund.performed_by,
                refunded_at=refund.refunded_at,
                created_at=refund.created_at,
                currency="INR",
            )
        )

    return refunds