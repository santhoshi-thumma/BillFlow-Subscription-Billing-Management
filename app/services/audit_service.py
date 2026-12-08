
from datetime import date, datetime, time, timezone

from fastapi import HTTPException
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Subscription,
    Invoice,
    Payment,
    Refund
)


# ============================================================
# VALIDATE AUDIT FILTERS
# ============================================================

def validate_audit_filters(
    skip: int,
    limit: int,
    customer_id: int | None = None,
    entity_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None
) -> None:

    if skip < 0:
        raise HTTPException(
            status_code=422,
            detail="Skip cannot be negative"
        )

    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=422,
            detail="Limit must be between 1 and 100"
        )

    if customer_id is not None and customer_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Customer ID must be greater than zero"
        )

    if entity_id is not None and entity_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Entity ID must be greater than zero"
        )

    if (
        from_date is not None
        and to_date is not None
        and from_date > to_date
    ):
        raise HTTPException(
            status_code=422,
            detail="From date cannot be after to date"
        )


# ============================================================
# CUSTOMER AUDIT ASSOCIATION
# ============================================================

def build_customer_audit_filter(customer_id: int):

    subscription_ids = (
        select(Subscription.id)
        .where(
            Subscription.customer_id == customer_id
        )
    )

    invoice_ids = (
        select(Invoice.id)
        .where(
            Invoice.customer_id == customer_id
        )
    )

    payment_ids = (
        select(Payment.id)
        .join(
            Invoice,
            Payment.invoice_id == Invoice.id
        )
        .where(
            Invoice.customer_id == customer_id
        )
    )

    refund_ids = (
        select(Refund.id)
        .join(
            Payment,
            Refund.payment_id == Payment.id
        )
        .join(
            Invoice,
            Payment.invoice_id == Invoice.id
        )
        .where(
            Invoice.customer_id == customer_id
        )
    )

    return or_(

        # Direct customer activities
        and_(
            AuditLog.entity_type == "customer",
            AuditLog.entity_id == customer_id
        ),

        # Subscription activities
        and_(
            AuditLog.entity_type == "subscription",
            AuditLog.entity_id.in_(subscription_ids)
        ),

        # Invoice activities
        and_(
            AuditLog.entity_type == "invoice",
            AuditLog.entity_id.in_(invoice_ids)
        ),

        # Payment activities
        and_(
            AuditLog.entity_type == "payment",
            AuditLog.entity_id.in_(payment_ids)
        ),

        # Refund activities
        and_(
            AuditLog.entity_type == "refund",
            AuditLog.entity_id.in_(refund_ids)
        )
    )


# ============================================================
# LIST AUDIT LOGS
# ============================================================

def list_audit_logs(
    db: Session,
    entity_type: str | None = None,
    entity_id: int | None = None,
    action: str | None = None,
    performed_by: str | None = None,
    skip: int = 0,
    limit: int = 50,
    customer_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None
) -> list[AuditLog]:

    validate_audit_filters(
        skip=skip,
        limit=limit,
        customer_id=customer_id,
        entity_id=entity_id,
        from_date=from_date,
        to_date=to_date
    )

    query = select(AuditLog)

    # Filter by entity type
    if entity_type:
        query = query.where(
            AuditLog.entity_type == entity_type
        )

    # Filter by entity ID
    if entity_id is not None:
        query = query.where(
            AuditLog.entity_id == entity_id
        )

    # Filter by action
    if action:
        query = query.where(
            AuditLog.action == action
        )

    # Filter by administrator or system actor
    if performed_by:
        query = query.where(
            AuditLog.performed_by.icontains(
                performed_by,
                autoescape=True
            )
        )

    # Filter by customer
    if customer_id is not None:
        query = query.where(
            build_customer_audit_filter(customer_id)
        )

    # Filter by starting date
    if from_date is not None:

        start_datetime = datetime.combine(
            from_date,
            time.min,
            tzinfo=timezone.utc
        )

        query = query.where(
            AuditLog.created_at >= start_datetime
        )

    # Filter by ending date
    if to_date is not None:

        end_datetime = datetime.combine(
            to_date,
            time.max,
            tzinfo=timezone.utc
        )

        query = query.where(
            AuditLog.created_at <= end_datetime
        )

    # Stable chronological ordering and pagination
    query = (
        query
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(query).all())


# ============================================================
# GET AUDIT LOG BY ID
# ============================================================

def get_audit_log(
    db: Session,
    log_id: int
) -> AuditLog:

    audit_log = db.get(AuditLog, log_id)

    if audit_log is None:
        raise HTTPException(
            status_code=404,
            detail="Audit log not found"
        )

    return audit_log
