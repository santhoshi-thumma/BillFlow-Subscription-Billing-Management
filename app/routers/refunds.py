"""
BillFlow - Subscription Billing Management

Refund History API
Milestone 3 - Task 2
"""

from datetime import date

from fastapi import APIRouter, Depends, Query, status

from sqlalchemy.orm import Session

from app.database import get_db

from app.models import User

from app.routers.auth import require_admin

from app.schemas import RefundHistoryResponse

from app.services.refund_history_service import (
    list_refunds,
)


router = APIRouter(
    prefix="/refunds",
    tags=["Refunds"],
)


# ============================================================
# RETRIEVE REFUND HISTORY
# ============================================================

@router.get(
    "",
    response_model=list[RefundHistoryResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve refund history",
    description=(
        "Retrieve refund records with associated customer, "
        "invoice and payment information. Supports search, "
        "customer filtering, invoice filtering, UTC date "
        "range filtering and pagination. Administrator "
        "access is required."
    ),
)
def retrieve_refunds(

    search: str | None = Query(
        default=None,
        max_length=150,
        description=(
            "Search by refund reference, invoice number, "
            "customer name, email, payment reference, "
            "refund reason or administrator"
        ),
    ),

    customer_id: int | None = Query(
        default=None,
        gt=0,
        description="Filter by customer ID",
    ),

    invoice_id: int | None = Query(
        default=None,
        gt=0,
        description="Filter by invoice ID",
    ),

    from_date: date | None = Query(
        default=None,
        description="Refund start date (UTC, inclusive)",
    ),

    to_date: date | None = Query(
        default=None,
        description="Refund end date (UTC, inclusive)",
    ),

    skip: int = Query(
        default=0,
        ge=0,
        description="Number of records to skip",
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
        description="Maximum number of refund records",
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin),

) -> list[RefundHistoryResponse]:

    return list_refunds(
        db=db,
        search=search,
        customer_id=customer_id,
        invoice_id=invoice_id,
        from_date=from_date,
        to_date=to_date,
        skip=skip,
        limit=limit,
    )