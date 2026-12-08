
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from fastapi import HTTPException
from collections import Counter

from app.schemas import CustomerActivitySummaryResponse
from app.schemas import (
    SubscriptionPlanChangeResponse,
    SubscriptionHistoryResponse
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Customer,
    Subscription,
    Plan,
    Invoice,
    Payment,
    Refund,
    AuditLog
)

from app.schemas import (
    BillingTimelineEvent,
    CustomerBillingHistoryResponse
)

from app.services.customer_service import get_customer
from app.services.audit_service import build_customer_audit_filter


# ============================================================
# MILESTONE 3 - TASK 3
# CUSTOMER BILLING HISTORY SERVICE
# ============================================================


# ============================================================
# FETCH CUSTOMER BILLING RECORDS
# ============================================================

def fetch_customer_billing_records(
    db: Session,
    customer_id: int
) -> dict:

    # Validate that the customer exists
    customer = get_customer(
        db=db,
        customer_id=customer_id
    )

    # Retrieve customer subscriptions
    subscriptions = list(
        db.scalars(
            select(Subscription)
            .where(
                Subscription.customer_id == customer_id
            )
            .order_by(Subscription.id)
        ).all()
    )

    # Retrieve customer invoices
    invoices = list(
        db.scalars(
            select(Invoice)
            .where(
                Invoice.customer_id == customer_id
            )
            .order_by(Invoice.id)
        ).all()
    )

    # Retrieve customer payment attempts
    payments = list(
        db.scalars(
            select(Payment)
            .join(
                Invoice,
                Payment.invoice_id == Invoice.id
            )
            .where(
                Invoice.customer_id == customer_id
            )
            .order_by(Payment.id)
        ).all()
    )

    # Retrieve customer refunds
    refunds = list(
        db.scalars(
            select(Refund)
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
            .order_by(Refund.id)
        ).all()
    )

    # Retrieve relevant billing audit events
    audit_logs = list(
        db.scalars(
            select(AuditLog)
            .where(
                build_customer_audit_filter(customer_id),
                AuditLog.entity_type.in_([
                    "subscription",
                    "invoice",
                    "payment",
                    "refund"
                ])
            )
            .order_by(
                AuditLog.created_at,
                AuditLog.id
            )
        ).all()
    )

    return {
        "customer": customer,
        "subscriptions": subscriptions,
        "invoices": invoices,
        "payments": payments,
        "refunds": refunds,
        "audit_logs": audit_logs
    }

# ============================================================
# BILLING TIMELINE UTILITY FUNCTIONS
# ============================================================


# Normalize timestamps to UTC
def normalize_timestamp(value: datetime) -> datetime:

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


# Safely convert historical financial amounts
def parse_timeline_amount(value) -> Decimal | None:

    if value is None or isinstance(value, bool):
        return None

    try:
        amount = Decimal(str(value))

        if not amount.is_finite():
            return None

        return amount

    except (InvalidOperation, ValueError, TypeError):
        return None


# Safely convert historical IDs
def parse_timeline_id(value) -> int | None:

    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value if value > 0 else None

    if isinstance(value, str) and value.isascii() and value.isdigit():

        try:
            result = int(value)
            return result if result > 0 else None

        except ValueError:
            return None

    return None


# Safely retrieve audit snapshots
def get_audit_snapshot(value) -> dict:

    if isinstance(value, dict):
        return value

    return {}


# Convert status identifiers into readable text
def format_timeline_status(status: str | None) -> str:

    if not status:
        return "Unknown"

    return str(status).replace("_", " ").title()


# Resolve historical plan names
def resolve_timeline_plan_name(
    plan_id: int | None,
    plan_names: dict[int, str],
    historical_name: str | None = None
) -> str | None:

    # Historical names take priority
    if historical_name and historical_name.strip():
        return historical_name.strip()

    if plan_id is None:
        return None

    # Fall back to the current plan catalogue
    return plan_names.get(
        plan_id,
        f"Plan #{plan_id}"
    )


# Retrieve available plan names
def fetch_timeline_plan_names(
    db: Session
) -> dict[int, str]:

    rows = db.execute(
        select(
            Plan.id,
            Plan.name
        )
    ).all()

    return {
        plan_id: plan_name
        for plan_id, plan_name in rows
    }

# ============================================================
# SUBSCRIPTION TIMELINE EVENT GENERATION
# ============================================================

def build_subscription_audit_event(
    log: AuditLog,
    customer_id: int,
    plan_names: dict[int, str]
) -> BillingTimelineEvent | None:

    if log.entity_type != "subscription":
        return None

    old_value = get_audit_snapshot(log.old_value)
    new_value = get_audit_snapshot(log.new_value)

    old_status = old_value.get("status")
    new_status = new_value.get("status")

    old_plan_name = None
    new_plan_name = None
    amount = None

    # --------------------------------------------------------
    # SUBSCRIPTION CREATED
    # --------------------------------------------------------

    if log.action == "created":

        event_type = "subscription_created"
        title = "Subscription Created"

        new_plan_name = resolve_timeline_plan_name(
            parse_timeline_id(new_value.get("plan_id")),
            plan_names,
            new_value.get("plan_name")
        )

        description = (
            f"Subscription #{log.entity_id} was created."
        )

        if new_plan_name:
            description += f" Plan: {new_plan_name}."

        if new_status:
            description += (
                f" Initial status: "
                f"{format_timeline_status(new_status)}."
            )

    # --------------------------------------------------------
    # SUBSCRIPTION PLAN CHANGED
    # --------------------------------------------------------

    elif log.action == "plan_changed":

        event_type = "subscription_plan_changed"
        title = "Plan Changed"

        old_plan_name = resolve_timeline_plan_name(
            parse_timeline_id(old_value.get("plan_id")),
            plan_names,
            old_value.get("plan_name")
        )

        new_plan_name = resolve_timeline_plan_name(
            parse_timeline_id(new_value.get("plan_id")),
            plan_names,
            new_value.get("plan_name")
        )

        description = (
            f"Subscription #{log.entity_id} changed from "
            f"{old_plan_name or 'Unknown plan'} to "
            f"{new_plan_name or 'Unknown plan'}."
        )

        amount = parse_timeline_amount(
            new_value.get("net_amount")
        )

    # --------------------------------------------------------
    # SUBSCRIPTION STATUS CHANGED
    # --------------------------------------------------------

    elif log.action == "status_changed":

        status_events = {
            "active": (
                "subscription_activated",
                "Subscription Activated"
            ),
            "paused": (
                "subscription_paused",
                "Subscription Paused"
            ),
            "cancelled": (
                "subscription_cancelled",
                "Subscription Cancelled"
            ),
            "past_due": (
                "subscription_past_due",
                "Subscription Past Due"
            ),
            "trial": (
                "subscription_trial",
                "Subscription Trial Started"
            )
        }

        event_type, title = status_events.get(
            new_status,
            (
                "subscription_status_changed",
                "Subscription Status Changed"
            )
        )

        description = (
            f"Subscription #{log.entity_id} changed from "
            f"{format_timeline_status(old_status)} to "
            f"{format_timeline_status(new_status)}."
        )

        reason = new_value.get("reason")

        if reason:
            description += f" Reason: {reason}."

    else:
        return None

    # --------------------------------------------------------
    # BUILD STANDARD TIMELINE EVENT
    # --------------------------------------------------------

    return BillingTimelineEvent(
        event_id=f"audit-{log.id}",
        event_type=event_type,
        title=title,
        description=description,
        entity_type="subscription",
        entity_id=log.entity_id,
        customer_id=customer_id,
        subscription_id=log.entity_id,
        invoice_id=parse_timeline_id(
            new_value.get("invoice_id")
        ),
        payment_id=parse_timeline_id(
            new_value.get("payment_id")
        ),
        amount=amount,
        old_status=old_status,
        new_status=new_status,
        old_plan_name=old_plan_name,
        new_plan_name=new_plan_name,
        performed_by=log.performed_by,
        occurred_at=normalize_timestamp(log.created_at),
        source="audit_log",
        audit_log_id=log.id
    )

# ============================================================
# INVOICE TIMELINE EVENT GENERATION
# ============================================================

def build_invoice_audit_event(
    log: AuditLog,
    customer_id: int,
    invoice: Invoice | None = None
) -> BillingTimelineEvent | None:

    if log.entity_type != "invoice":
        return None

    old_value = get_audit_snapshot(log.old_value)
    new_value = get_audit_snapshot(log.new_value)

    old_status = old_value.get("status")
    new_status = new_value.get("status")

    subscription_id = parse_timeline_id(
        new_value.get("subscription_id")
    )

    invoice_number = new_value.get("invoice_number")

    if invoice is not None:

        if subscription_id is None:
            subscription_id = invoice.subscription_id

        if not invoice_number:
            invoice_number = invoice.invoice_number

    invoice_label = (
        invoice_number or f"#{log.entity_id}"
    )

    amount = None

    # --------------------------------------------------------
    # INVOICE GENERATED
    # --------------------------------------------------------

    if log.action == "created":

        event_type = "invoice_generated"
        title = "Invoice Generated"

        amount = parse_timeline_amount(
            new_value.get("total_amount")
        )

        if amount is None and invoice is not None:
            amount = parse_timeline_amount(
                invoice.total_amount
            )

        description = (
            f"Invoice {invoice_label} was generated."
        )

        plan_name = new_value.get("plan_name")

        if not plan_name and invoice is not None:
            plan_name = invoice.plan_name

        if plan_name:
            description += f" Plan: {plan_name}."

        if amount is not None:
            description += f" Total: INR {amount:,.2f}."

        due_date = new_value.get("due_date")

        if due_date:
            description += f" Due date: {due_date}."

    # --------------------------------------------------------
    # INVOICE PAYMENT STATUS CHANGED
    # --------------------------------------------------------

    elif log.action == "payment_status_changed":

        event_type = "invoice_status_changed"
        title = "Invoice Status Changed"

        description = (
            f"Invoice {invoice_label} changed from "
            f"{format_timeline_status(old_status)} to "
            f"{format_timeline_status(new_status)}."
        )

    else:
        return None

    # --------------------------------------------------------
    # BUILD STANDARD TIMELINE EVENT
    # --------------------------------------------------------

    return BillingTimelineEvent(
        event_id=f"audit-{log.id}",
        event_type=event_type,
        title=title,
        description=description,
        entity_type="invoice",
        entity_id=log.entity_id,
        customer_id=customer_id,
        subscription_id=subscription_id,
        invoice_id=log.entity_id,
        payment_id=parse_timeline_id(
            new_value.get("payment_id")
        ),
        amount=amount,
        old_status=old_status,
        new_status=new_status,
        reference=invoice_number,
        performed_by=log.performed_by,
        occurred_at=normalize_timestamp(log.created_at),
        source="audit_log",
        audit_log_id=log.id
    )

# ============================================================
# PAYMENT TIMELINE EVENT GENERATION
# ============================================================

def build_payment_audit_event(
    log: AuditLog,
    customer_id: int,
    payment: Payment | None = None,
    invoice: Invoice | None = None
) -> BillingTimelineEvent | None:

    if log.entity_type != "payment":
        return None

    old_value = get_audit_snapshot(log.old_value)
    new_value = get_audit_snapshot(log.new_value)

    old_status = old_value.get("status")
    new_status = new_value.get("status")

    invoice_id = parse_timeline_id(
        new_value.get("invoice_id")
    )

    subscription_id = parse_timeline_id(
        new_value.get("subscription_id")
    )

    payment_reference = new_value.get(
        "payment_reference"
    )

    amount = parse_timeline_amount(
        new_value.get("amount")
    )

    # Use associated payment record as a fallback
    if payment is not None:

        if invoice_id is None:
            invoice_id = payment.invoice_id

        if not payment_reference:
            payment_reference = payment.payment_reference

        if amount is None:
            amount = parse_timeline_amount(
                payment.amount
            )

    # Resolve associated subscription
    if invoice is not None:

        if invoice_id is None:
            invoice_id = invoice.id

        if subscription_id is None:
            subscription_id = invoice.subscription_id

    payment_label = (
        payment_reference or f"#{log.entity_id}"
    )

    # --------------------------------------------------------
    # PAYMENT FAILED
    # --------------------------------------------------------

    if log.action == "payment_failed":

        event_type = "payment_failed"
        title = "Payment Failed"

        description = (
            f"Payment {payment_label} was unsuccessful."
        )

        failure_reason = new_value.get("failure_reason")

        if not failure_reason and payment is not None:
            failure_reason = payment.failure_reason

        if failure_reason:
            description += (
                f" Reason: {failure_reason}."
            )

    # --------------------------------------------------------
    # PAYMENT SUCCESSFUL
    # --------------------------------------------------------

    elif log.action == "payment_success":

        event_type = "payment_received"
        title = "Payment Received"

        description = (
            f"Payment {payment_label} "
            f"was successfully received."
        )

    # --------------------------------------------------------
    # REFUND EVENTS HANDLED SEPARATELY
    # --------------------------------------------------------

    elif log.action in (
        "payment_refunded",
        "refund_completed"
    ):

        return None

    else:
        return None

    # Append financial information
    if amount is not None:
        description += f" Amount: INR {amount:,.2f}."

    if invoice is not None:
        description += (
            f" Invoice: {invoice.invoice_number}."
        )

    elif invoice_id is not None:
        description += f" Invoice #{invoice_id}."

    # --------------------------------------------------------
    # BUILD STANDARD TIMELINE EVENT
    # --------------------------------------------------------

    return BillingTimelineEvent(
        event_id=f"audit-{log.id}",
        event_type=event_type,
        title=title,
        description=description,
        entity_type="payment",
        entity_id=log.entity_id,
        customer_id=customer_id,
        subscription_id=subscription_id,
        invoice_id=invoice_id,
        payment_id=log.entity_id,
        amount=amount,
        old_status=old_status,
        new_status=new_status,
        reference=payment_reference,
        performed_by=log.performed_by,
        occurred_at=normalize_timestamp(log.created_at),
        source="audit_log",
        audit_log_id=log.id
    )

# ============================================================
# REFUND TIMELINE EVENT GENERATION
# ============================================================

def build_refund_audit_event(
    log: AuditLog,
    customer_id: int,
    payment: Payment | None = None,
    invoice: Invoice | None = None,
    refund: Refund | None = None
) -> BillingTimelineEvent | None:

    if log.entity_type != "payment":
        return None

    if log.action not in (
        "payment_refunded",
        "refund_completed"
    ):
        return None

    old_value = get_audit_snapshot(log.old_value)
    new_value = get_audit_snapshot(log.new_value)

    payment_id = log.entity_id

    invoice_id = parse_timeline_id(
        new_value.get("invoice_id")
    )

    subscription_id = parse_timeline_id(
        new_value.get("subscription_id")
    )

    refund_id = None

    refund_reference = new_value.get(
        "refund_reference"
    )

    refund_reason = new_value.get(
        "refund_reason"
    )

    amount = parse_timeline_amount(
        new_value.get("refund_amount")
    )

    if amount is None:
        amount = parse_timeline_amount(
            new_value.get("amount")
        )

    # --------------------------------------------------------
    # REFUND RECORD FALLBACK
    # --------------------------------------------------------

    if refund is not None:

        refund_id = refund.id

        if not refund_reference:
            refund_reference = refund.refund_reference

        if not refund_reason:
            refund_reason = refund.reason

        if amount is None:
            amount = parse_timeline_amount(
                refund.amount
            )

    # --------------------------------------------------------
    # PAYMENT RECORD FALLBACK
    # --------------------------------------------------------

    if payment is not None:

        if invoice_id is None:
            invoice_id = payment.invoice_id

        if amount is None:
            amount = parse_timeline_amount(
                payment.amount
            )

    # --------------------------------------------------------
    # INVOICE RECORD FALLBACK
    # --------------------------------------------------------

    if invoice is not None:

        if invoice_id is None:
            invoice_id = invoice.id

        if subscription_id is None:
            subscription_id = invoice.subscription_id

    # --------------------------------------------------------
    # GENERATE REFUND DESCRIPTION
    # --------------------------------------------------------

    description = (
        f"A refund was issued for payment #{payment_id}."
    )

    if amount is not None:
        description += (
            f" Refund amount: INR {amount:,.2f}."
        )

    if refund_reason:
        description += f" Reason: {refund_reason}."

    if refund_reference:
        description += (
            f" Refund reference: {refund_reference}."
        )

    if invoice is not None:
        description += (
            f" Invoice: {invoice.invoice_number}."
        )

    # --------------------------------------------------------
    # BUILD STANDARD TIMELINE EVENT
    # --------------------------------------------------------

    return BillingTimelineEvent(
        event_id=f"audit-{log.id}",
        event_type="refund_issued",
        title="Refund Issued",
        description=description,
        entity_type="refund",
        entity_id=(
            refund_id
            if refund_id is not None
            else payment_id
        ),
        customer_id=customer_id,
        subscription_id=subscription_id,
        invoice_id=invoice_id,
        payment_id=payment_id,
        refund_id=refund_id,
        amount=amount,
        old_status=old_value.get("status"),
        new_status=(
            new_value.get("status") or "refunded"
        ),
        reference=refund_reference,
        performed_by=log.performed_by,
        occurred_at=normalize_timestamp(
            log.created_at
        ),
        source="audit_log",
        audit_log_id=log.id
    )


# ============================================================
# REFUND AUDIT LOG DEDUPLICATION
# ============================================================

def select_refund_audit_logs(
    audit_logs: list[AuditLog]
) -> list[AuditLog]:

    selected_logs: dict[int, AuditLog] = {}

    action_priority = {
        "payment_refunded": 1,
        "refund_completed": 2
    }

    for log in audit_logs:

        if log.entity_type != "payment":
            continue

        if log.action not in action_priority:
            continue

        payment_id = log.entity_id

        existing_log = selected_logs.get(
            payment_id
        )

        if existing_log is None:

            selected_logs[payment_id] = log

            continue

        current_priority = action_priority[
            log.action
        ]

        existing_priority = action_priority[
            existing_log.action
        ]

        # Prefer the detailed refund completion record
        if current_priority > existing_priority:

            selected_logs[payment_id] = log

        # Resolve repeated records deterministically
        elif current_priority == existing_priority:

            current_order = (
                normalize_timestamp(log.created_at),
                log.id
            )

            existing_order = (
                normalize_timestamp(
                    existing_log.created_at
                ),
                existing_log.id
            )

            if current_order > existing_order:

                selected_logs[payment_id] = log

    return sorted(
        selected_logs.values(),
        key=lambda log: (
            normalize_timestamp(log.created_at),
            log.id
        )
    )

# ============================================================
# BILLING RECORD FALLBACK EVENTS
# ============================================================

def build_missing_billing_events(
    records: dict,
    existing_events: list[BillingTimelineEvent],
    plan_names: dict[int, str]
) -> list[BillingTimelineEvent]:

    customer = records["customer"]

    fallback_events = []

    existing_keys = {
        (event.event_type, event.entity_id)
        for event in existing_events
    }

    existing_refund_payments = {
        event.payment_id
        for event in existing_events
        if event.event_type == "refund_issued"
    }

    invoices_by_id = {
        invoice.id: invoice
        for invoice in records["invoices"]
    }

    # --------------------------------------------------------
    # MISSING SUBSCRIPTION CREATION EVENTS
    # --------------------------------------------------------

    for subscription in records["subscriptions"]:

        if (
            "subscription_created",
            subscription.id
        ) in existing_keys:
            continue

        plan_name = resolve_timeline_plan_name(
            subscription.plan_id,
            plan_names
        )

        description = (
            f"Subscription #{subscription.id} exists "
            f"in the billing records. "
            f"Current plan: {plan_name or 'Unknown'}. "
            f"Original creation audit record unavailable."
        )

        fallback_events.append(
            BillingTimelineEvent(
                event_id=(
                    f"record-subscription-{subscription.id}"
                ),
                event_type="subscription_created",
                title="Subscription Created",
                description=description,
                entity_type="subscription",
                entity_id=subscription.id,
                customer_id=customer.id,
                subscription_id=subscription.id,
                occurred_at=normalize_timestamp(
                    subscription.created_at
                ),
                source="billing_record"
            )
        )

    # --------------------------------------------------------
    # MISSING INVOICE GENERATION EVENTS
    # --------------------------------------------------------

    for invoice in records["invoices"]:

        if (
            "invoice_generated",
            invoice.id
        ) in existing_keys:
            continue

        description = (
            f"Invoice {invoice.invoice_number} "
            f"was generated. "
            f"Total: INR {invoice.total_amount:,.2f}. "
            f"Original generation audit record unavailable."
        )

        fallback_events.append(
            BillingTimelineEvent(
                event_id=f"record-invoice-{invoice.id}",
                event_type="invoice_generated",
                title="Invoice Generated",
                description=description,
                entity_type="invoice",
                entity_id=invoice.id,
                customer_id=customer.id,
                subscription_id=invoice.subscription_id,
                invoice_id=invoice.id,
                amount=invoice.total_amount,
                reference=invoice.invoice_number,
                occurred_at=normalize_timestamp(
                    invoice.created_at
                ),
                source="billing_record"
            )
        )

    # --------------------------------------------------------
    # MISSING PAYMENT EVENTS
    # --------------------------------------------------------

    for payment in records["payments"]:

        invoice = invoices_by_id.get(
            payment.invoice_id
        )

        if invoice is None:
            continue

        if payment.status == "failed":

            event_type = "payment_failed"
            title = "Payment Failed"
            historical_status = "failed"

            description = (
                f"Payment {payment.payment_reference} "
                f"was unsuccessful."
            )

            if payment.failure_reason:
                description += (
                    f" Reason: {payment.failure_reason}."
                )

        elif payment.status in (
            "success",
            "refunded"
        ):

            event_type = "payment_received"
            title = "Payment Received"
            historical_status = "success"

            description = (
                f"Payment {payment.payment_reference} "
                f"was successfully received."
            )

        else:
            continue

        if (
            event_type,
            payment.id
        ) in existing_keys:
            continue

        description += (
            f" Amount: INR {payment.amount:,.2f}. "
            f"Original payment audit record unavailable."
        )

        fallback_events.append(
            BillingTimelineEvent(
                event_id=(
                    f"record-payment-{payment.id}"
                ),
                event_type=event_type,
                title=title,
                description=description,
                entity_type="payment",
                entity_id=payment.id,
                customer_id=customer.id,
                subscription_id=invoice.subscription_id,
                invoice_id=invoice.id,
                payment_id=payment.id,
                amount=payment.amount,
                new_status=historical_status,
                reference=payment.payment_reference,
                occurred_at=normalize_timestamp(
                    payment.payment_date
                    or payment.created_at
                ),
                source="billing_record"
            )
        )

    # --------------------------------------------------------
    # MISSING REFUND EVENTS
    # --------------------------------------------------------

    payments_by_id = {
        payment.id: payment
        for payment in records["payments"]
    }

    for refund in records["refunds"]:

        if refund.payment_id in existing_refund_payments:
            continue

        payment = payments_by_id.get(
            refund.payment_id
        )

        if payment is None:
            continue

        invoice = invoices_by_id.get(
            payment.invoice_id
        )

        if invoice is None:
            continue

        description = (
            f"A refund was issued for payment "
            f"#{payment.id}. "
            f"Refund amount: INR {refund.amount:,.2f}. "
            f"Reason: {refund.reason}. "
            f"Original refund audit record unavailable."
        )

        fallback_events.append(
            BillingTimelineEvent(
                event_id=f"record-refund-{refund.id}",
                event_type="refund_issued",
                title="Refund Issued",
                description=description,
                entity_type="refund",
                entity_id=refund.id,
                customer_id=customer.id,
                subscription_id=invoice.subscription_id,
                invoice_id=invoice.id,
                payment_id=payment.id,
                refund_id=refund.id,
                amount=refund.amount,
                new_status="refunded",
                reference=refund.refund_reference,
                performed_by=refund.performed_by,
                occurred_at=normalize_timestamp(
                    refund.refunded_at
                ),
                source="billing_record"
            )
        )

    return fallback_events

# ============================================================
# UNIFIED CUSTOMER BILLING TIMELINE
# ============================================================

def get_customer_billing_history(
    db: Session,
    customer_id: int
) -> CustomerBillingHistoryResponse:

    # --------------------------------------------------------
    # FETCH CUSTOMER BILLING RECORDS
    # --------------------------------------------------------

    records = fetch_customer_billing_records(
        db=db,
        customer_id=customer_id
    )

    customer = records["customer"]

    plan_names = fetch_timeline_plan_names(db)

    subscriptions_by_id = {
        subscription.id: subscription
        for subscription in records["subscriptions"]
    }

    invoices_by_id = {
        invoice.id: invoice
        for invoice in records["invoices"]
    }

    payments_by_id = {
        payment.id: payment
        for payment in records["payments"]
    }

    refunds_by_payment_id = {
        refund.payment_id: refund
        for refund in records["refunds"]
    }

    audit_logs = records["audit_logs"]

    events: list[BillingTimelineEvent] = []

    # --------------------------------------------------------
    # PROCESS SUBSCRIPTION, INVOICE AND PAYMENT AUDIT LOGS
    # --------------------------------------------------------

    for log in audit_logs:

        event = None

        # Subscription events
        if log.entity_type == "subscription":

            subscription = subscriptions_by_id.get(
                log.entity_id
            )

            if subscription is None:
                continue

            event = build_subscription_audit_event(
                log=log,
                customer_id=customer.id,
                plan_names=plan_names
            )

        # Invoice events
        elif log.entity_type == "invoice":

            invoice = invoices_by_id.get(
                log.entity_id
            )

            if invoice is None:
                continue

            event = build_invoice_audit_event(
                log=log,
                customer_id=customer.id,
                invoice=invoice
            )

        # Payment events
        elif log.entity_type == "payment":

            payment = payments_by_id.get(
                log.entity_id
            )

            if payment is None:
                continue

            invoice = invoices_by_id.get(
                payment.invoice_id
            )

            if invoice is None:
                continue

            event = build_payment_audit_event(
                log=log,
                customer_id=customer.id,
                payment=payment,
                invoice=invoice
            )

        if event is not None:
            events.append(event)

    # --------------------------------------------------------
    # PROCESS UNIQUE REFUND AUDIT LOGS
    # --------------------------------------------------------

    refund_logs = select_refund_audit_logs(
        audit_logs
    )

    for log in refund_logs:

        payment = payments_by_id.get(
            log.entity_id
        )

        if payment is None:
            continue

        invoice = invoices_by_id.get(
            payment.invoice_id
        )

        if invoice is None:
            continue

        refund = refunds_by_payment_id.get(
            payment.id
        )

        event = build_refund_audit_event(
            log=log,
            customer_id=customer.id,
            payment=payment,
            invoice=invoice,
            refund=refund
        )

        if event is not None:
            events.append(event)

    # --------------------------------------------------------
    # RECOVER MISSING BILLING EVENTS
    # --------------------------------------------------------

    fallback_events = build_missing_billing_events(
        records=records,
        existing_events=events,
        plan_names=plan_names
    )

    events.extend(fallback_events)

    # --------------------------------------------------------
    # REMOVE DUPLICATE EVENT IDENTIFIERS
    # --------------------------------------------------------

    unique_events = {}

    for event in events:

        if event.event_id not in unique_events:

            unique_events[event.event_id] = event

    events = list(unique_events.values())

    # --------------------------------------------------------
    # CHRONOLOGICAL SORTING
    # OLDEST EVENT FIRST
    # --------------------------------------------------------

    events.sort(
        key=lambda event: (
            event.occurred_at,
            event.audit_log_id is None,
            event.audit_log_id or 0,
            event.event_id
        )
    )

    # --------------------------------------------------------
    # BUILD CUSTOMER BILLING HISTORY RESPONSE
    # --------------------------------------------------------

    return CustomerBillingHistoryResponse(
        customer_id=customer.id,
        customer_name=customer.name,
        customer_email=customer.email,
        company_name=customer.company_name,
        total_events=len(events),
        total_subscriptions=len(
            records["subscriptions"]
        ),
        total_invoices=len(
            records["invoices"]
        ),
        total_payments=len(
            records["payments"]
        ),
        total_refunds=len(
            records["refunds"]
        ),
        currency="INR",
        events=events
    )


# ============================================================
# SUBSCRIPTION CHANGE HISTORY SERVICE
# ============================================================

def get_subscription_history(
    db: Session,
    subscription_id: int
) -> SubscriptionHistoryResponse:

    # --------------------------------------------------------
    # VALIDATE SUBSCRIPTION ID
    # --------------------------------------------------------

    if subscription_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Subscription ID must be greater than zero."
        )

    # --------------------------------------------------------
    # FETCH SUBSCRIPTION
    # --------------------------------------------------------

    subscription = db.get(
        Subscription,
        subscription_id
    )

    if subscription is None:

        raise HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

    # --------------------------------------------------------
    # FETCH CUSTOMER AND PLAN INFORMATION
    # --------------------------------------------------------

    customer = get_customer(
        db=db,
        customer_id=subscription.customer_id
    )

    plan_names = fetch_timeline_plan_names(db)

    current_plan_name = resolve_timeline_plan_name(
        subscription.plan_id,
        plan_names
    )

    # --------------------------------------------------------
    # FETCH HISTORICAL PLAN CHANGE AUDIT RECORDS
    # --------------------------------------------------------

    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity_type == "subscription",
            AuditLog.entity_id == subscription_id,
            AuditLog.action == "plan_changed"
        )
        .order_by(
            AuditLog.created_at,
            AuditLog.id
        )
    ).all()

    plan_changes = []

    # --------------------------------------------------------
    # BUILD HISTORICAL PLAN CHANGE RESPONSES
    # --------------------------------------------------------

    for log in logs:

        old_value = get_audit_snapshot(
            log.old_value
        )

        new_value = get_audit_snapshot(
            log.new_value
        )

        old_plan_id = parse_timeline_id(
            old_value.get("plan_id")
        )

        new_plan_id = parse_timeline_id(
            new_value.get("plan_id")
        )

        old_historical_name = old_value.get(
            "plan_name"
        )

        new_historical_name = new_value.get(
            "plan_name"
        )

        if not isinstance(old_historical_name, str):
            old_historical_name = None

        if not isinstance(new_historical_name, str):
            new_historical_name = None

        old_plan_name = resolve_timeline_plan_name(
            old_plan_id,
            plan_names,
            old_historical_name
        )

        new_plan_name = resolve_timeline_plan_name(
            new_plan_id,
            plan_names,
            new_historical_name
        )

        adjustment_type = new_value.get(
            "adjustment_type"
        )

        if not isinstance(adjustment_type, str):
            adjustment_type = None

        change = SubscriptionPlanChangeResponse(

            audit_log_id=log.id,

            subscription_id=subscription_id,

            old_plan_id=old_plan_id,

            new_plan_id=new_plan_id,

            old_plan_name=old_plan_name,

            new_plan_name=new_plan_name,

            old_plan_price=parse_timeline_amount(
                old_value.get("plan_price")
            ),

            new_plan_price=parse_timeline_amount(
                new_value.get("plan_price")
            ),

            adjustment_type=adjustment_type,

            charge_amount=parse_timeline_amount(
                new_value.get("charge_amount")
            ),

            credit_amount=parse_timeline_amount(
                new_value.get("credit_amount")
            ),

            net_amount=parse_timeline_amount(
                new_value.get("net_amount")
            ),

            amount_due=parse_timeline_amount(
                new_value.get("amount_due")
            ),

            customer_credit=parse_timeline_amount(
                new_value.get("customer_credit")
            ),

            currency="INR",

            performed_by=log.performed_by,

            occurred_at=normalize_timestamp(
                log.created_at
            )
        )

        plan_changes.append(change)

    # --------------------------------------------------------
    # RETRIEVE ASSOCIATED BILLING TIMELINE
    # --------------------------------------------------------

    customer_history = get_customer_billing_history(
        db=db,
        customer_id=customer.id
    )

    subscription_events = [

        event

        for event in customer_history.events

        if event.subscription_id == subscription_id

    ]

    # --------------------------------------------------------
    # BUILD FINAL SUBSCRIPTION HISTORY RESPONSE
    # --------------------------------------------------------

    return SubscriptionHistoryResponse(

        subscription_id=subscription.id,

        customer_id=customer.id,

        customer_name=customer.name,

        current_plan_id=subscription.plan_id,

        current_plan_name=(
            current_plan_name or "Unknown"
        ),

        current_status=subscription.status,

        total_plan_changes=len(plan_changes),

        total_events=len(subscription_events),

        currency="INR",

        plan_changes=plan_changes,

        events=subscription_events
    )

# ============================================================
# CUSTOMER ACTIVITY SUMMARY SERVICE
# ============================================================

def get_customer_activity_summary(
    db: Session,
    customer_id: int
) -> CustomerActivitySummaryResponse:

    # --------------------------------------------------------
    # VALIDATE CUSTOMER ID
    # --------------------------------------------------------

    if customer_id <= 0:

        raise HTTPException(
            status_code=422,
            detail="Customer ID must be greater than zero."
        )

    # --------------------------------------------------------
    # FETCH CUSTOMER BILLING RECORDS
    # --------------------------------------------------------

    records = fetch_customer_billing_records(
        db=db,
        customer_id=customer_id
    )

    customer = records["customer"]

    subscriptions = records["subscriptions"]

    invoices = records["invoices"]

    payments = records["payments"]

    refunds = records["refunds"]

    # --------------------------------------------------------
    # SUBSCRIPTION STATISTICS
    # --------------------------------------------------------

    subscription_counts = Counter(
        subscription.status
        for subscription in subscriptions
    )

    # --------------------------------------------------------
    # INVOICE STATISTICS
    # --------------------------------------------------------

    invoice_counts = Counter(
        invoice.status
        for invoice in invoices
    )

    # --------------------------------------------------------
    # PAYMENT STATISTICS
    # --------------------------------------------------------

    payment_counts = Counter(
        payment.status
        for payment in payments
    )

    # --------------------------------------------------------
    # FINANCIAL CALCULATIONS
    # --------------------------------------------------------

    zero = Decimal("0.00")

    # Total billed amount excluding draft and void invoices

    total_billed = sum(
        (
            invoice.total_amount
            for invoice in invoices
            if invoice.status in (
                "paid",
                "unpaid",
                "failed"
            )
        ),
        zero
    )

    # Gross successful payments, including refunded payments

    total_paid = sum(
        (
            payment.amount
            for payment in payments
            if payment.status in (
                "success",
                "refunded"
            )
        ),
        zero
    )

    # Total amount returned to the customer

    total_refunded = sum(
        (
            refund.amount
            for refund in refunds
        ),
        zero
    )

    # Actual retained payment amount

    net_paid = total_paid - total_refunded

    # Outstanding unpaid and failed invoices

    total_outstanding = sum(
        (
            invoice.total_amount
            for invoice in invoices
            if invoice.status in (
                "unpaid",
                "failed"
            )
        ),
        zero
    )

    # --------------------------------------------------------
    # VALIDATE FINANCIAL CONSISTENCY
    # --------------------------------------------------------

    if net_paid < zero:

        raise HTTPException(
            status_code=500,
            detail=(
                "Customer payment and refund records "
                "are financially inconsistent."
            )
        )

    # --------------------------------------------------------
    # BUILD CUSTOMER ACTIVITY SUMMARY RESPONSE
    # --------------------------------------------------------

    return CustomerActivitySummaryResponse(

        customer_id=customer.id,

        customer_name=customer.name,

        customer_email=customer.email,

        company_name=customer.company_name,

        # Subscription statistics

        total_subscriptions=len(subscriptions),

        active_subscriptions=subscription_counts["active"],

        trial_subscriptions=subscription_counts["trial"],

        past_due_subscriptions=subscription_counts["past_due"],

        paused_subscriptions=subscription_counts["paused"],

        cancelled_subscriptions=subscription_counts["cancelled"],

        # Invoice statistics

        total_invoices=len(invoices),

        paid_invoices=invoice_counts["paid"],

        unpaid_invoices=invoice_counts["unpaid"],

        failed_invoices=invoice_counts["failed"],

        draft_invoices=invoice_counts["draft"],

        void_invoices=invoice_counts["void"],

        # Payment statistics

        total_payments=len(payments),

        successful_payments=payment_counts["success"],

        failed_payments=payment_counts["failed"],

        pending_payments=payment_counts["pending"],

        refunded_payments=payment_counts["refunded"],

        # Refund statistics

        refunds=len(refunds),

        # Financial summary

        total_billed=total_billed.quantize(
            Decimal("0.01")
        ),

        total_paid=total_paid.quantize(
            Decimal("0.01")
        ),

        total_refunded=total_refunded.quantize(
            Decimal("0.01")
        ),

        net_paid=net_paid.quantize(
            Decimal("0.01")
        ),

        total_outstanding=total_outstanding.quantize(
            Decimal("0.01")
        ),

        currency="INR"
    )
