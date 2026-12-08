
from datetime import date, datetime, time, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException, status

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, aliased

from app.models import Invoice, Payment

from app.schemas import (
    PaymentDetailsResponse,
    PaymentMethod,
    PaymentResponse,
    PaymentStatus,
    PaymentSummaryResponse,
    FailedPaymentResponse,
)


# ============================================================
# PAYMENT MANAGEMENT CONFIGURATION
# ============================================================

DEFAULT_PAYMENT_LIMIT = 50
MAX_PAYMENT_LIMIT = 100
MAX_SEARCH_LENGTH = 150


# ============================================================
# PAYMENT DETAILS RESPONSE BUILDER
# ============================================================

def build_payment_details_response(
    payment: Payment,
    invoice: Invoice,
) -> PaymentDetailsResponse:

    payment_data = PaymentResponse.model_validate(
        payment
    ).model_dump()

    return PaymentDetailsResponse(
        **payment_data,
        invoice_number=invoice.invoice_number,
        customer_id=invoice.customer_id,
        customer_name=invoice.customer_name,
        customer_email=invoice.customer_email,
        subscription_id=invoice.subscription_id,
        plan_name=invoice.plan_name,
        invoice_total=invoice.total_amount,
        invoice_status=invoice.status,
        currency="INR",
    )


# ============================================================
# PAYMENT HISTORY VALIDATION
# ============================================================

def validate_payment_history_filters(
    skip: int,
    limit: int,
    from_date: date | None = None,
    to_date: date | None = None,
) -> None:

    if skip < 0:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Skip must be greater than or equal to zero",
        )

    if limit < 1 or limit > MAX_PAYMENT_LIMIT:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Limit must be between 1 and 100",
        )

    if (
        from_date is not None
        and to_date is not None
        and from_date > to_date
    ):

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="From date cannot be after to date",
        )


# ============================================================
# SAFE SEARCH PATTERN
# ============================================================

def build_payment_search_pattern(
    search: str,
) -> str:

    search = search.strip()

    if len(search) > MAX_SEARCH_LENGTH:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Search cannot exceed 150 characters",
        )

    escaped_search = (
        search
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )

    return f"%{escaped_search}%"


# ============================================================
# PAYMENT HISTORY SERVICE
# ============================================================

def list_payments(
    db: Session,
    search: str | None = None,
    payment_status: PaymentStatus | None = None,
    payment_method: PaymentMethod | None = None,
    invoice_id: int | None = None,
    customer_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    skip: int = 0,
    limit: int = DEFAULT_PAYMENT_LIMIT,
) -> list[PaymentDetailsResponse]:

    validate_payment_history_filters(
        skip=skip,
        limit=limit,
        from_date=from_date,
        to_date=to_date,
    )

    if invoice_id is not None and invoice_id <= 0:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invoice ID must be greater than zero",
        )

    if customer_id is not None and customer_id <= 0:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Customer ID must be greater than zero",
        )

    statement = (
        select(Payment, Invoice)
        .join(
            Invoice,
            Payment.invoice_id == Invoice.id,
        )
    )

    # --------------------------------------------------------
    # SEARCH FILTER
    # --------------------------------------------------------

    if search and search.strip():

        pattern = build_payment_search_pattern(
            search
        )

        statement = statement.where(
            or_(
                Payment.payment_reference.ilike(
                    pattern, escape="\\"
                ),
                Payment.request_id.ilike(
                    pattern, escape="\\"
                ),
                Payment.gateway_transaction_id.ilike(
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
            )
        )

    # --------------------------------------------------------
    # PAYMENT STATUS FILTER
    # --------------------------------------------------------

    if payment_status is not None:

        statement = statement.where(
            Payment.status == payment_status.value
        )

    # --------------------------------------------------------
    # PAYMENT METHOD FILTER
    # --------------------------------------------------------

    if payment_method is not None:

        statement = statement.where(
            Payment.payment_method == payment_method.value
        )

    # --------------------------------------------------------
    # INVOICE FILTER
    # --------------------------------------------------------

    if invoice_id is not None:

        statement = statement.where(
            Payment.invoice_id == invoice_id
        )

    # --------------------------------------------------------
    # CUSTOMER FILTER
    # --------------------------------------------------------

    if customer_id is not None:

        statement = statement.where(
            Invoice.customer_id == customer_id
        )

    # --------------------------------------------------------
    # DATE RANGE FILTERS - UTC
    # --------------------------------------------------------

    if from_date is not None:

        start_datetime = datetime.combine(
            from_date,
            time.min,
            tzinfo=timezone.utc,
        )

        statement = statement.where(
            Payment.created_at >= start_datetime
        )

    if to_date is not None:

        end_datetime = datetime.combine(
            to_date,
            time.max,
            tzinfo=timezone.utc,
        )

        statement = statement.where(
            Payment.created_at <= end_datetime
        )

    # --------------------------------------------------------
    # SORTING AND PAGINATION
    # --------------------------------------------------------

    statement = (
        statement
        .order_by(
            Payment.created_at.desc(),
            Payment.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    rows = db.execute(statement).all()

    # --------------------------------------------------------
    # BUILD ENRICHED PAYMENT RESPONSES
    # --------------------------------------------------------

    return [
        build_payment_details_response(
            payment=payment,
            invoice=invoice,
        )
        for payment, invoice in rows
    ]

# ============================================================
# INDIVIDUAL PAYMENT DETAILS SERVICE
# ============================================================

def get_payment_details(
    db: Session,
    payment_id: int,
) -> PaymentDetailsResponse:

    # Validate payment identifier

    if payment_id <= 0:

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Payment ID must be greater than zero",
        )

    # Retrieve payment and associated invoice

    statement = (
        select(Payment, Invoice)
        .join(
            Invoice,
            Payment.invoice_id == Invoice.id,
        )
        .where(
            Payment.id == payment_id
        )
    )

    row = db.execute(
        statement
    ).one_or_none()

    # Handle nonexistent payment

    if row is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found",
        )

    payment, invoice = row

    # Build enriched payment response

    return build_payment_details_response(
        payment=payment,
        invoice=invoice,
    )

# ============================================================
# FINANCIAL SUMMARY CONFIGURATION
# ============================================================

MONEY_PRECISION = Decimal("0.01")
PERCENTAGE_PRECISION = Decimal("0.01")


# ============================================================
# PAYMENT SUCCESS RATE CALCULATION
# ============================================================

def calculate_payment_success_rate(
    successful_payments: int,
    failed_payments: int,
    refunded_payments: int,
) -> Decimal:

    originally_successful = (
        successful_payments
        + refunded_payments
    )

    completed_payments = (
        successful_payments
        + failed_payments
        + refunded_payments
    )

    if completed_payments == 0:

        return Decimal("0.00")

    success_rate = (
        Decimal(originally_successful)
        / Decimal(completed_payments)
        * Decimal("100")
    )

    return success_rate.quantize(
        PERCENTAGE_PRECISION,
        rounding=ROUND_HALF_UP,
    )


# ============================================================
# PROFESSIONAL FINANCIAL SUMMARY SERVICE
# ============================================================

def get_payment_summary(
    db: Session,
) -> PaymentSummaryResponse:

    # Calculate all financial metrics using
    # a single database aggregation query.

    statement = select(

        func.count(Payment.id).label(
            "total_payments"
        ),

        func.count(Payment.id).filter(
            Payment.status == "success"
        ).label(
            "successful_payments"
        ),

        func.count(Payment.id).filter(
            Payment.status == "failed"
        ).label(
            "failed_payments"
        ),

        func.count(Payment.id).filter(
            Payment.status == "pending"
        ).label(
            "pending_payments"
        ),

        func.count(Payment.id).filter(
            Payment.status == "refunded"
        ).label(
            "refunded_payments"
        ),

        func.coalesce(
            func.sum(Payment.amount).filter(
                Payment.status.in_(
                    ["success", "refunded"]
                )
            ),
            Decimal("0.00"),
        ).label(
            "total_collected"
        ),

        func.coalesce(
            func.sum(Payment.amount).filter(
                Payment.status == "refunded"
            ),
            Decimal("0.00"),
        ).label(
            "total_refunded"
        ),

    )

    result = db.execute(statement).one()

    # --------------------------------------------------------
    # PAYMENT COUNTS
    # --------------------------------------------------------

    total_payments = int(
        result.total_payments
    )

    successful_payments = int(
        result.successful_payments
    )

    failed_payments = int(
        result.failed_payments
    )

    pending_payments = int(
        result.pending_payments
    )

    refunded_payments = int(
        result.refunded_payments
    )

    # --------------------------------------------------------
    # FINANCIAL CALCULATIONS
    # --------------------------------------------------------

    total_collected = Decimal(
        str(result.total_collected)
    ).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )

    total_refunded = Decimal(
        str(result.total_refunded)
    ).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )

    net_collected = (
        total_collected - total_refunded
    ).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )

    # --------------------------------------------------------
    # SUCCESS RATE
    # --------------------------------------------------------

    success_rate = calculate_payment_success_rate(
        successful_payments=successful_payments,
        failed_payments=failed_payments,
        refunded_payments=refunded_payments,
    )

    # --------------------------------------------------------
    # FINANCIAL SUMMARY RESPONSE
    # --------------------------------------------------------

    return PaymentSummaryResponse(
        total_payments=total_payments,
        successful_payments=successful_payments,
        failed_payments=failed_payments,
        pending_payments=pending_payments,
        refunded_payments=refunded_payments,
        total_collected=total_collected,
        total_refunded=total_refunded,
        net_collected=net_collected,
        success_rate=success_rate,
        currency="INR",
    )
# ============================================================
# MILESTONE 3 - FAILED PAYMENT RETRY POLICY
# ============================================================

MAX_RETRY_ATTEMPTS = 3

RETRY_DELAYS_HOURS = (24, 48, 72)


def calculate_retry_information(
    total_attempts: int,
    last_failed_at: datetime,
    current_time: datetime | None = None,
) -> dict:

    if total_attempts < 1:
        raise ValueError(
            "Total attempts must be at least one"
        )

    if current_time is None:
        current_time = datetime.now(timezone.utc)

    if last_failed_at.tzinfo is None:
        last_failed_at = last_failed_at.replace(
            tzinfo=timezone.utc
        )

    if current_time.tzinfo is None:
        current_time = current_time.replace(
            tzinfo=timezone.utc
        )

    retry_attempt_count = total_attempts - 1

    if retry_attempt_count >= MAX_RETRY_ATTEMPTS:

        return {
            "total_attempts": total_attempts,
            "retry_attempt_count": retry_attempt_count,
            "max_retry_attempts": MAX_RETRY_ATTEMPTS,
            "next_retry_date": None,
            "retry_eligible": False,
            "retry_status": "exhausted",
        }

    delay_hours = RETRY_DELAYS_HOURS[
        retry_attempt_count
    ]

    next_retry_date = (
        last_failed_at
        + timedelta(hours=delay_hours)
    )

    retry_eligible = (
        current_time >= next_retry_date
    )

    return {
        "total_attempts": total_attempts,
        "retry_attempt_count": retry_attempt_count,
        "max_retry_attempts": MAX_RETRY_ATTEMPTS,
        "next_retry_date": next_retry_date,
        "retry_eligible": retry_eligible,
        "retry_status": (
            "ready" if retry_eligible else "waiting"
        ),
    }
# ============================================================
# MILESTONE 3 - FAILED PAYMENT QUEUE SERVICE
# ============================================================

def list_failed_payments(
    db: Session,
    search: str | None = None,
    customer_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    skip: int = 0,
    limit: int = DEFAULT_PAYMENT_LIMIT,
) -> list[FailedPaymentResponse]:

    validate_payment_history_filters(
        skip=skip,
        limit=limit,
        from_date=from_date,
        to_date=to_date,
    )

    if customer_id is not None and customer_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Customer ID must be greater than zero",
        )

    # Separate aliases for payment history analysis

    newer_payment = aliased(Payment)

    attempt_payment = aliased(Payment)

    # Check whether a newer payment attempt exists

    newer_payment_exists = (
        select(newer_payment.id)
        .where(
            newer_payment.invoice_id == Payment.invoice_id,
            or_(
                newer_payment.created_at > Payment.created_at,
                (
                    newer_payment.created_at == Payment.created_at
                )
                & (newer_payment.id > Payment.id),
            ),
        )
        .correlate(Payment)
        .exists()
    )

    # Count recorded payment attempts for the invoice

    total_attempts = (
        select(func.count(attempt_payment.id))
        .where(
            attempt_payment.invoice_id == Payment.invoice_id
        )
        .correlate(Payment)
        .scalar_subquery()
    )

    # Retrieve unresolved failed payments only

    statement = (
        select(
            Payment,
            Invoice,
            total_attempts.label("total_attempts"),
        )
        .join(
            Invoice,
            Payment.invoice_id == Invoice.id,
        )
        .where(
            Payment.status == "failed",
            Invoice.status.in_(["failed", "unpaid"]),
            ~newer_payment_exists,
        )
    )

    # Search filter

    if search and search.strip():

        pattern = build_payment_search_pattern(search)

        statement = statement.where(
            or_(
                Invoice.invoice_number.ilike(
                    pattern, escape="\\"
                ),
                Invoice.customer_name.ilike(
                    pattern, escape="\\"
                ),
                Invoice.customer_email.ilike(
                    pattern, escape="\\"
                ),
                Payment.payment_reference.ilike(
                    pattern, escape="\\"
                ),
                Payment.gateway_transaction_id.ilike(
                    pattern, escape="\\"
                ),
            )
        )

    # Customer filter

    if customer_id is not None:

        statement = statement.where(
            Invoice.customer_id == customer_id
        )

    # Latest failure timestamp

    failure_timestamp = func.coalesce(
        Payment.payment_date,
        Payment.created_at,
    )

    # Date range filters

    if from_date is not None:

        start_datetime = datetime.combine(
            from_date,
            time.min,
            tzinfo=timezone.utc,
        )

        statement = statement.where(
            failure_timestamp >= start_datetime
        )

    if to_date is not None:

        end_datetime = datetime.combine(
            to_date,
            time.max,
            tzinfo=timezone.utc,
        )

        statement = statement.where(
            failure_timestamp <= end_datetime
        )

    # Sorting and pagination

    statement = (
        statement
        .order_by(
            failure_timestamp.desc(),
            Payment.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    rows = db.execute(statement).all()

    failed_payments = []

    current_time = datetime.now(timezone.utc)

    for payment, invoice, attempt_count in rows:

        payment_details = build_payment_details_response(
            payment=payment,
            invoice=invoice,
        )

        last_failed_at = (
            payment.payment_date
            or payment.created_at
        )

        retry_information = calculate_retry_information(
            total_attempts=int(attempt_count),
            last_failed_at=last_failed_at,
            current_time=current_time,
        )

        failed_payments.append(
            FailedPaymentResponse(
                **payment_details.model_dump(),
                **retry_information,
            )
        )

    return failed_payments