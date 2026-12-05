
"""
BillFlow Automatic Billing Service.

Automatically processes active subscriptions,
generates eligible invoices, prevents duplicate
billing and records processing results.
"""

import logging

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import (
    Subscription,
    BillingCycle,
    Invoice
)

from app.services.invoice_service import (
    generate_invoice
)


logger = logging.getLogger(__name__)


# ==========================================
# ACTIVE SUBSCRIPTION RETRIEVAL
# ==========================================

def get_active_subscription_ids(
    db: Session
) -> list[int]:

    query = (
        select(Subscription.id)
        .where(Subscription.status == "active")
        .order_by(Subscription.id)
    )

    return list(db.scalars(query).all())


# ==========================================
# BILLING ELIGIBILITY CHECK
# ==========================================

def requires_invoice(
    db: Session,
    subscription_id: int
) -> bool:

    today = datetime.now(timezone.utc).date()

    subscription = db.get(
        Subscription,
        subscription_id
    )

    if subscription is None:
        return False

    if subscription.status != "active":
        return False

    billing_start = (
        subscription.trial_end_date
        or subscription.start_date
    )

    if billing_start > today:
        return False

    latest_cycle = db.scalar(
        select(BillingCycle)
        .where(
            BillingCycle.subscription_id
            == subscription_id
        )
        .order_by(
            BillingCycle.cycle_start_date.desc()
        )
        .limit(1)
    )

    # First billing cycle has not been created.

    if latest_cycle is None:
        return True

    # Do not generate invoices before the cycle starts.

    if latest_cycle.cycle_start_date > today:
        return False

    # A new billing period is due.

    if today >= latest_cycle.renewal_date:
        return True

    # Check whether the current cycle already
    # has an invoice.

    existing_invoice_id = db.scalar(
        select(Invoice.id)
        .where(
            Invoice.billing_cycle_id
            == latest_cycle.id
        )
    )

    return existing_invoice_id is None


# ==========================================
# AUTOMATIC BILLING PROCESS
# ==========================================

def run_automatic_billing(
    dry_run: bool = True
) -> dict:

    started_at = datetime.now(timezone.utc)

    summary = {
        "started_at": started_at.isoformat(),
        "dry_run": dry_run,
        "total_subscriptions": 0,
        "eligible": 0,
        "generated": 0,
        "skipped": 0,
        "failed": 0,
        "invoice_ids": [],
        "eligible_subscription_ids": [],
        "errors": []
    }

    tax_rate = Decimal(
        settings.BILLING_DEFAULT_TAX_RATE
    )

    system_actor = settings.BILLING_SYSTEM_ACTOR

    logger.info(
        "Automatic billing started. Dry run: %s",
        dry_run
    )

    # Retrieve active subscription IDs.

    with SessionLocal() as db:

        subscription_ids = (
            get_active_subscription_ids(db)
        )

    summary["total_subscriptions"] = len(
        subscription_ids
    )

    # Process each subscription independently.

    for subscription_id in subscription_ids:

        with SessionLocal() as db:

            try:

                if not requires_invoice(
                    db=db,
                    subscription_id=subscription_id
                ):

                    summary["skipped"] += 1

                    logger.info(
                        "Subscription %s skipped.",
                        subscription_id
                    )

                    continue

                summary["eligible"] += 1

                summary[
                    "eligible_subscription_ids"
                ].append(subscription_id)

                # Dry run performs eligibility
                # checks without generating invoices.

                if dry_run:

                    logger.info(
                        "Subscription %s is eligible.",
                        subscription_id
                    )

                    continue

                invoice = generate_invoice(
                    db=db,
                    subscription_id=subscription_id,
                    tax_rate=tax_rate,
                    performed_by=system_actor
                )

                summary["generated"] += 1

                summary["invoice_ids"].append(
                    invoice.id
                )

                logger.info(
                    "Invoice %s processed for "
                    "subscription %s.",
                    invoice.invoice_number,
                    subscription_id
                )

            except HTTPException as error:

                db.rollback()

                summary["failed"] += 1

                summary["errors"].append({
                    "subscription_id": subscription_id,
                    "status_code": error.status_code,
                    "detail": str(error.detail)
                })

                logger.warning(
                    "Billing failed for subscription %s: %s",
                    subscription_id,
                    error.detail
                )

            except Exception:

                db.rollback()

                summary["failed"] += 1

                summary["errors"].append({
                    "subscription_id": subscription_id,
                    "detail": "Unexpected billing error"
                })

                logger.exception(
                    "Unexpected billing error "
                    "for subscription %s.",
                    subscription_id
                )

    finished_at = datetime.now(timezone.utc)

    summary["finished_at"] = (
        finished_at.isoformat()
    )

    summary["duration_seconds"] = round(
        (finished_at - started_at).total_seconds(),
        3
    )

    logger.info(
        "Automatic billing completed: "
        "total=%s, eligible=%s, generated=%s, "
        "skipped=%s, failed=%s",
        summary["total_subscriptions"],
        summary["eligible"],
        summary["generated"],
        summary["skipped"],
        summary["failed"]
    )

    return summary
