from datetime import datetime, timezone
from enum import Enum

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Subscription, AuditLog
from app.models import Plan

class SubscriptionStatus(str, Enum):
    TRIAL = "trial"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    PAUSED = "paused"
    CANCELLED = "cancelled"


# Define all permitted status transitions
ALLOWED_TRANSITIONS = {
    SubscriptionStatus.TRIAL: {
        SubscriptionStatus.ACTIVE,
        SubscriptionStatus.CANCELLED
    },

    SubscriptionStatus.ACTIVE: {
        SubscriptionStatus.PAST_DUE,
        SubscriptionStatus.PAUSED,
        SubscriptionStatus.CANCELLED
    },

    SubscriptionStatus.PAST_DUE: {
        SubscriptionStatus.ACTIVE,
        SubscriptionStatus.CANCELLED
    },
    SubscriptionStatus.PAUSED: {
        SubscriptionStatus.ACTIVE,
        SubscriptionStatus.CANCELLED
    },

    SubscriptionStatus.CANCELLED: set()
}


def is_valid_transition(
    current_status: str,
    new_status: str
) -> bool:
    """Check whether a status transition is allowed."""

    try:
        current = SubscriptionStatus(current_status)
        target = SubscriptionStatus(new_status)

    except ValueError:
        return False

    return target in ALLOWED_TRANSITIONS[current]


def change_subscription_status(
    db: Session,
    subscription_id: int,
    new_status: SubscriptionStatus,
    performed_by: str
) -> Subscription:
    """Validate, update and audit a subscription status."""

    # Lock the record during the update
    subscription = db.scalar(
        select(Subscription)
        .where(Subscription.id == subscription_id)
        .with_for_update()
    )

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

    old_status = subscription.status
    target_status = new_status.value

    # Prevent invalid transitions
    if not is_valid_transition(
        old_status,
        target_status
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid status transition: "
                f"{old_status} -> {target_status}"
            )
        )

    now = datetime.now(timezone.utc)

    # Update subscription status
    subscription.status = target_status
    subscription.status_changed_at = now

    if new_status == SubscriptionStatus.CANCELLED:
        subscription.end_date = now.date()

    # Record the status change
    audit_log = AuditLog(
        entity_type="subscription",
        entity_id=subscription.id,
        action="status_changed",
        old_value={
            "status": old_status
        },
        new_value={
            "status": target_status,
            "changed_at": now.isoformat()
        },
        performed_by=performed_by
    )

    try:
        db.add(audit_log)
        db.commit()
        db.refresh(subscription)

    except Exception:
        db.rollback()
        raise

    return subscription

from datetime import timedelta
from app.models import Customer, Plan


def create_subscription(
    db: Session,
    customer_id: int,
    plan_id: int,
    performed_by: str
) -> Subscription:

    # Validate customer
    customer = db.get(Customer, customer_id)

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    # Validate and lock subscription plan
    plan = db.scalar(
        select(Plan)
        .where(Plan.id == plan_id)
        .with_for_update()
    )

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription plan not found"
        )

    # Prevent subscription to archived plans
    if plan.archived:
        raise HTTPException(
            status_code=409,
            detail="Cannot subscribe to an archived plan"
        )

    # Calculate subscription dates
    now = datetime.now(timezone.utc)
    start_date = now.date()

    # Determine initial subscription status
    if plan.trial_days > 0:

        initial_status = SubscriptionStatus.TRIAL

        trial_end_date = (
            start_date
            + timedelta(days=plan.trial_days)
        )

    else:

        initial_status = SubscriptionStatus.ACTIVE

        trial_end_date = None

    # Create subscription record
    subscription = Subscription(
        customer_id=customer.id,
        plan_id=plan.id,
        status=initial_status.value,
        start_date=start_date,
        end_date=None,
        trial_end_date=trial_end_date,
        status_changed_at=now
    )

    try:
        db.add(subscription)
        db.flush()

        # Record subscription creation
        audit_log = AuditLog(
            entity_type="subscription",
            entity_id=subscription.id,
            action="created",
            old_value=None,
            new_value={
                "customer_id": customer.id,
                "plan_id": plan.id,
                "status": initial_status.value,
                "start_date": start_date.isoformat(),
                "trial_end_date": (
                    trial_end_date.isoformat()
                    if trial_end_date else None
                )
            },
            performed_by=performed_by
        )

        db.add(audit_log)

        db.commit()
        db.refresh(subscription)

        return subscription

    except Exception:
        db.rollback()
        raise
def change_subscription_plan(
    db: Session,
    subscription_id: int,
    new_plan_id: int,
    performed_by: str
) -> Subscription:

    subscription = db.scalar(
        select(Subscription)
        .where(Subscription.id == subscription_id)
        .with_for_update()
    )

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

    if subscription.status not in ("trial", "active"):
        raise HTTPException(
            status_code=409,
            detail="Only trial or active subscriptions can change plans"
        )

    new_plan = db.scalar(
        select(Plan)
        .where(Plan.id == new_plan_id)
        .with_for_update()
    )

    if new_plan is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription plan not found"
        )

    if new_plan.archived:
        raise HTTPException(
            status_code=409,
            detail="Cannot change to an archived plan"
        )

    if subscription.plan_id == new_plan_id:
        raise HTTPException(
            status_code=409,
            detail="Subscription already uses this plan"
        )

    old_plan_id = subscription.plan_id
    subscription.plan_id = new_plan_id

    audit_log = AuditLog(
        entity_type="subscription",
        entity_id=subscription.id,
        action="plan_changed",
        old_value={
            "plan_id": old_plan_id
        },
        new_value={
            "plan_id": new_plan_id
        },
        performed_by=performed_by
    )

    try:
        db.add(audit_log)
        db.commit()
        db.refresh(subscription)

    except Exception:
        db.rollback()
        raise

    return subscription