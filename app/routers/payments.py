
"""
BillFlow - Subscription Billing Management

Payment Management REST API

Milestone 2 - Task 3
"""

from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    Path,
    Query,
    status,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.models import User

from app.routers.auth import require_admin

from app.schemas import (
    PaymentProcessRequest,
    PaymentProcessResponse,
    PaymentDetailsResponse,
    PaymentSummaryResponse,
    PaymentRefundRequest,
    PaymentRefundResponse,
    PaymentStatus,
    PaymentMethod,
    FailedPaymentResponse,
)
from app.services.payment_service import (
    process_payment,
)

from app.services.payment_management_service import (
    list_payments,
    get_payment_details,
    get_payment_summary,
    list_failed_payments,
)

from app.services.refund_service import (
    process_refund,
)


# ============================================================
# ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
)


# ============================================================
# PROCESS INVOICE PAYMENT
# ============================================================

@router.post(
    "/process",
    response_model=PaymentProcessResponse,
    status_code=status.HTTP_200_OK,
    summary="Process invoice payment",
    description=(
        "Process an invoice payment using the mock "
        "payment gateway with transaction safety "
        "and duplicate request protection."
    ),
)
def process_invoice_payment(
    request: PaymentProcessRequest,

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_admin
    ),
) -> PaymentProcessResponse:

    return process_payment(
        db=db,
        request=request,
        performed_by=current_user.email,
    )


# ============================================================
# PAYMENT HISTORY
# ============================================================

@router.get(
    "",
    response_model=list[PaymentDetailsResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve payment history",
    description=(
        "Retrieve payment transactions with search, "
        "status filters, payment method filters, "
        "date filters and pagination."
    ),
)
def retrieve_payment_history(

    search: str | None = Query(
        default=None,
        max_length=150,
        description=(
            "Search payment reference, request ID, "
            "gateway transaction ID, invoice number, "
            "customer name, email or plan name."
        ),
    ),

    payment_status: PaymentStatus | None = Query(
        default=None,
        description="Filter by payment status",
    ),

    payment_method: PaymentMethod | None = Query(
        default=None,
        description="Filter by payment method",
    ),

    invoice_id: int | None = Query(
        default=None,
        gt=0,
    ),

    customer_id: int | None = Query(
        default=None,
        gt=0,
    ),

    from_date: date | None = Query(
        default=None,
        description="Start date in UTC, inclusive",
    ),

    to_date: date | None = Query(
        default=None,
        description="End date in UTC, inclusive",
    ),

    skip: int = Query(
        default=0,
        ge=0,
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_admin
    ),

) -> list[PaymentDetailsResponse]:

    return list_payments(
        db=db,

        search=search,

        payment_status=payment_status,

        payment_method=payment_method,

        invoice_id=invoice_id,

        customer_id=customer_id,

        from_date=from_date,

        to_date=to_date,

        skip=skip,

        limit=limit,
    )


# ============================================================
# PAYMENT FINANCIAL SUMMARY
# ============================================================

@router.get(
    "/summary",
    response_model=PaymentSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve payment financial summary",
    description=(
        "Retrieve payment counts, gross collections, "
        "refund totals, net collections and "
        "payment success rate."
    ),
)
def retrieve_payment_summary(

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_admin
    ),

) -> PaymentSummaryResponse:

    return get_payment_summary(
        db=db,
    )
# ============================================================
# MILESTONE 3 - FAILED PAYMENT QUEUE
# ============================================================

@router.get(
    "/failed",
    response_model=list[FailedPaymentResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve failed payment queue",
    description=(
        "Retrieve unresolved failed payments with "
        "customer details, invoice information, "
        "retry attempt counts and recommended "
        "next retry dates."
    ),
)
def retrieve_failed_payments(

    search: str | None = Query(
        default=None,
        max_length=150,
        description=(
            "Search invoice number, customer name, "
            "email or payment reference."
        ),
    ),

    customer_id: int | None = Query(
        default=None,
        gt=0,
    ),

    from_date: date | None = Query(
        default=None,
        description="Failure start date in UTC",
    ),

    to_date: date | None = Query(
        default=None,
        description="Failure end date in UTC",
    ),

    skip: int = Query(
        default=0,
        ge=0,
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_admin
    ),

) -> list[FailedPaymentResponse]:

    return list_failed_payments(
        db=db,
        search=search,
        customer_id=customer_id,
        from_date=from_date,
        to_date=to_date,
        skip=skip,
        limit=limit,
    )

# ============================================================
# INDIVIDUAL PAYMENT DETAILS
# ============================================================

@router.get(
    "/{payment_id}",
    response_model=PaymentDetailsResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve payment details",
    description=(
        "Retrieve an individual payment along with "
        "associated invoice, customer, subscription "
        "and plan information."
    ),
)
def retrieve_payment_details(

    payment_id: int = Path(
        ...,
        gt=0,
        description="Unique payment identifier",
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_admin
    ),

) -> PaymentDetailsResponse:

    return get_payment_details(
        db=db,
        payment_id=payment_id,
    )


# ============================================================
# PROCESS FULL PAYMENT REFUND
# ============================================================

@router.post(
    "/{payment_id}/refund",
    response_model=PaymentRefundResponse,
    status_code=status.HTTP_200_OK,
    summary="Process full payment refund",
    description=(
        "Process a full mock refund for a successful "
        "payment. Includes persistent idempotency, "
        "database locking, webhook event recording "
        "and financial audit logging."
    ),
)
def refund_invoice_payment(

    request: PaymentRefundRequest,

    payment_id: int = Path(
        ...,
        gt=0,
        description="Payment identifier to refund",
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(
        require_admin
    ),

) -> PaymentRefundResponse:

    return process_refund(
        db=db,

        payment_id=payment_id,

        request=request,

        performed_by=current_user.email,
    )
