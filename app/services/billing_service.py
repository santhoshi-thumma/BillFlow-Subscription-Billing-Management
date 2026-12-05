from calendar import monthrange
from datetime import date
from datetime import timedelta, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Subscription, Plan, BillingCycle

def calculate_renewal_date(
    anchor_date: date,
    billing_interval: str,
    cycle_number: int = 1
) -> date:
    """
    Calculate the renewal date using calendar-based
    monthly or yearly billing intervals.

    Preserves the original billing day whenever possible.
    """

    if cycle_number < 1:
        raise ValueError(
            "Cycle number must be greater than zero"
        )

    if billing_interval == "monthly":
        months_to_add = cycle_number

    elif billing_interval == "yearly":
        months_to_add = cycle_number * 12

    else:
        raise ValueError(
            "Unsupported billing interval"
        )

    total_months = (
        anchor_date.year * 12
        + anchor_date.month - 1
        + months_to_add
    )

    target_year, month_index = divmod(
        total_months, 12
    )

    target_month = month_index + 1

    last_day = monthrange(
        target_year,
        target_month
    )[1]

    target_day = min(
        anchor_date.day,
        last_day
    )

    return date(
        target_year,
        target_month,
        target_day
    )
def generate_billing_cycle(
    db: Session,
    subscription_id: int
) -> BillingCycle:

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

    if subscription.status != "active":
        raise HTTPException(
            status_code=409,
            detail="Only active subscriptions can generate billing cycles"
        )

    plan = db.get(Plan, subscription.plan_id)

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription plan not found"
        )

    today = datetime.now(timezone.utc).date()

    anchor_date = (
        subscription.trial_end_date
        or subscription.start_date
    )

    existing_cycles = db.scalars(
        select(BillingCycle)
        .where(
            BillingCycle.subscription_id == subscription_id
        )
        .order_by(BillingCycle.cycle_start_date)
    ).all()

    if existing_cycles:

        latest_cycle = existing_cycles[-1]

        if today < latest_cycle.renewal_date:
            return latest_cycle

        cycle_start = latest_cycle.renewal_date

        cycle_number = len(existing_cycles) + 1

        renewal_date = calculate_renewal_date(
            anchor_date,
            plan.billing_interval,
            cycle_number
        )

        if renewal_date <= cycle_start:
            raise HTTPException(
                status_code=409,
                detail="Billing schedule requires recalculation"
            )

        latest_cycle.status = "completed"

    else:

        cycle_start = anchor_date

        if today < cycle_start:
            raise HTTPException(
                status_code=409,
                detail="Billing period has not started yet"
            )

        renewal_date = calculate_renewal_date(
            anchor_date,
            plan.billing_interval
        )

    billing_cycle = BillingCycle(
        subscription_id=subscription_id,
        cycle_start_date=cycle_start,
        cycle_end_date=renewal_date - timedelta(days=1),
        renewal_date=renewal_date,
        status="pending"
    )

    try:
        db.add(billing_cycle)
        db.commit()
        db.refresh(billing_cycle)

    except Exception:
        db.rollback()
        raise

    return billing_cycle
def get_billing_cycles(
    db: Session,
    subscription_id: int
) -> list[BillingCycle]:

    subscription = db.get(
        Subscription,
        subscription_id
    )

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found"
        )

    return list(
        db.scalars(
            select(BillingCycle)
            .where(
                BillingCycle.subscription_id == subscription_id
            )
            .order_by(
                BillingCycle.cycle_start_date.desc()
            )
        ).all()
    )