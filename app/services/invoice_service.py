
from datetime import datetime, timedelta, timezone, date
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, or_, and_, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Invoice,
    Subscription,
    Customer,
    Plan,
    BillingCycle,
    AuditLog,
    Payment,
    Refund
)

from app.services.billing_service import (
    generate_billing_cycle
)


# ==========================================
# BILLFLOW - INVOICE CONFIGURATION
# ==========================================

PAYMENT_DUE_DAYS = 7
MONEY_PRECISION = Decimal("0.01")
MAX_INVOICE_AMOUNT = Decimal("9999999999.99")


# ==========================================
# FINANCIAL CALCULATIONS
# ==========================================

def calculate_invoice_amounts(
    plan_price: Decimal,
    tax_rate: Decimal
) -> tuple[Decimal, Decimal, Decimal]:

    if not plan_price.is_finite() or plan_price < 0:
        raise ValueError("Invalid plan price")

    if not tax_rate.is_finite() or not (
        Decimal("0") <= tax_rate <= Decimal("100")
    ):
        raise ValueError(
            "Tax rate must be between 0 and 100"
        )

    subtotal = plan_price.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP
    )

    tax_amount = (
        subtotal * tax_rate / Decimal("100")
    ).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP
    )

    total_amount = subtotal + tax_amount

    if total_amount > MAX_INVOICE_AMOUNT:
        raise ValueError(
            "Invoice amount exceeds the supported limit"
        )

    return subtotal, tax_amount, total_amount


# ==========================================
# UNIQUE INVOICE NUMBER GENERATION
# ==========================================

def generate_invoice_number() -> str:

    date_part = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d")

    unique_part = uuid4().hex.upper()

    return f"BF-INV-{date_part}-{unique_part}"


# ==========================================
# GENERATE INVOICE
# ==========================================

def generate_invoice(
    db: Session,
    subscription_id: int,
    tax_rate: Decimal,
    performed_by: str
) -> Invoice:

    try:

        # Generate or retrieve the billing cycle
        billing_cycle = generate_billing_cycle(
            db=db,
            subscription_id=subscription_id
        )

        billing_cycle_id = billing_cycle.id

        # Lock subscription for invoice generation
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
                detail="Subscription not found"
            )

        if subscription.status != "active":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Only active subscriptions "
                    "can generate invoices"
                )
            )

        # Validate billing cycle ownership
        billing_cycle = db.scalar(
            select(BillingCycle)
            .where(
                BillingCycle.id == billing_cycle_id,
                BillingCycle.subscription_id
                == subscription_id
            )
            .with_for_update()
            .execution_options(
                populate_existing=True
            )
        )

        if billing_cycle is None:
            raise HTTPException(
                status_code=409,
                detail="Invalid billing cycle"
            )

        # Prevent duplicate invoices
        existing_invoice = db.scalar(
            select(Invoice).where(
                Invoice.billing_cycle_id
                == billing_cycle_id
            )
        )

        if existing_invoice is not None:

            if existing_invoice.tax_rate != tax_rate:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "An invoice already exists "
                        "with a different tax rate"
                    )
                )

            return existing_invoice

        today = datetime.now(timezone.utc).date()

        # Prevent billing an outdated or future cycle
        if not (
            billing_cycle.cycle_start_date
            <= today
            <= billing_cycle.cycle_end_date
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Billing cycle is outside the "
                    "current billing period"
                )
            )

        # Retrieve customer information
        customer = db.get(
            Customer,
            subscription.customer_id
        )

        if customer is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found"
            )

        # Retrieve plan information
        plan = db.scalar(
            select(Plan)
            .where(
                Plan.id == subscription.plan_id
            )
            .with_for_update()
            .execution_options(
                populate_existing=True
            )
        )

        if plan is None:
            raise HTTPException(
                status_code=404,
                detail="Subscription plan not found"
            )

        # Calculate invoice amounts
        try:

            subtotal, tax_amount, total_amount = (
                calculate_invoice_amounts(
                    plan_price=Decimal(plan.price),
                    tax_rate=tax_rate
                )
            )

        except ValueError as error:

            raise HTTPException(
                status_code=422,
                detail=str(error)
            ) from error

        # Create invoice with historical snapshots
        invoice = Invoice(

            invoice_number=generate_invoice_number(),

            subscription_id=subscription.id,
            customer_id=customer.id,
            billing_cycle_id=billing_cycle.id,

            customer_name=customer.name,
            customer_email=customer.email,
            company_name=customer.company_name,

            plan_name=plan.name,
            billing_interval=plan.billing_interval,

            invoice_date=today,

            due_date=today + timedelta(
                days=PAYMENT_DUE_DAYS
            ),

            subtotal=subtotal,
            tax_rate=tax_rate,
            tax_amount=tax_amount,
            total_amount=total_amount,

            status="unpaid"
        )

        db.add(invoice)

        # Obtain invoice ID before audit logging
        db.flush()

        # Record invoice generation activity
        audit_log = AuditLog(

            entity_type="invoice",

            entity_id=invoice.id,

            action="created",

            old_value=None,

            new_value={
                "invoice_number": invoice.invoice_number,
                "subscription_id": subscription.id,
                "customer_id": customer.id,
                "billing_cycle_id": billing_cycle.id,
                "customer_name": customer.name,
                "plan_name": plan.name,
                "subtotal": str(subtotal),
                "tax_rate": str(tax_rate),
                "tax_amount": str(tax_amount),
                "total_amount": str(total_amount),
                "invoice_date": today.isoformat(),
                "due_date": invoice.due_date.isoformat(),
                "status": "unpaid"
            },

            performed_by=performed_by
        )

        db.add(audit_log)

        # Save invoice and audit log together
        db.commit()

        db.refresh(invoice)

        return invoice

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Invoice generation conflict. "
                "An invoice may already exist."
            )
        ) from error

    except Exception:

        db.rollback()

        raise


# ==========================================
# GET INVOICE BY ID
# ==========================================

def get_invoice(
    db: Session,
    invoice_id: int
) -> Invoice:

    monitoring_status = (
        invoice_monitoring_status_expression()
    )

    result = db.execute(
        select(
            Invoice,
            monitoring_status.label("monitoring_status")
        ).where(
            Invoice.id == invoice_id
        )
    ).one_or_none()

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found"
        )

    invoice, current_monitoring_status = result

    invoice.monitoring_status = current_monitoring_status

    return invoice
def invoice_monitoring_status_expression():

    refund_exists = (
        select(Refund.id)
        .join(
            Payment,
            Refund.payment_id == Payment.id
        )
        .where(
            Payment.invoice_id == Invoice.id,
            Payment.status == "refunded"
        )
        .correlate(Invoice)
        .exists()
    )

    return case(
        (
            and_(
                Invoice.status == "unpaid",
                refund_exists
            ),
            "refunded"
        ),
        else_=Invoice.status
    )

# ==========================================
# LIST, SEARCH AND FILTER INVOICES
# ==========================================

def list_invoices(
    db: Session,
    search: str | None = None,
    status: str | None = None,
    customer_id: int | None = None,
    subscription_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    skip: int = 0,
    limit: int = 50
) -> list[Invoice]:

    monitoring_status = invoice_monitoring_status_expression()

    query = select(
        Invoice,
        monitoring_status.label("monitoring_status")
    )

    # Search invoice and customer information
    if search:

        search = search.strip()

        if search:

            conditions = [

                Invoice.invoice_number.icontains(
                    search,
                    autoescape=True
                ),

                Invoice.customer_name.icontains(
                    search,
                    autoescape=True
                ),

                Invoice.customer_email.icontains(
                    search,
                    autoescape=True
                ),

                Invoice.plan_name.icontains(
                    search,
                    autoescape=True
                ),

                Invoice.company_name.icontains(
                    search,
                    autoescape=True
                )
            ]

            try:

                search_date = date.fromisoformat(
                    search
                )

                conditions.append(
                    Invoice.invoice_date == search_date
                )

            except ValueError:
                pass

            query = query.where(
                or_(*conditions)
            )

    # Filter by invoice status

    if status is not None:

        if status not in (
            "draft",
            "unpaid",
            "paid",
            "void",
            "failed",
            "refunded"
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid invoice status"
            )

        query = query.where(
            monitoring_status == status
        )

    # Filter by customer
    if customer_id is not None:

        query = query.where(
            Invoice.customer_id == customer_id
        )

    # Filter by subscription
    if subscription_id is not None:

        query = query.where(
            Invoice.subscription_id == subscription_id
        )

    # Validate date range
    if (
        date_from is not None
        and date_to is not None
        and date_from > date_to
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "Start date cannot be after end date"
            )
        )

    # Filter by invoice date
    if date_from is not None:

        query = query.where(
            Invoice.invoice_date >= date_from
        )

    if date_to is not None:

        query = query.where(
            Invoice.invoice_date <= date_to
        )

    # Latest invoices first
    query = (
        query
        .order_by(
            Invoice.created_at.desc(),
            Invoice.id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    results = db.execute(query).all()

    invoices = []

    for invoice, current_monitoring_status in results:

        invoice.monitoring_status = current_monitoring_status

        invoices.append(invoice)

    return invoices
