"""
BillFlow - Subscription Billing Management

Subscription Query Service

Provides read-only subscription information for
the subscription management dashboard.
"""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.models import (
    Subscription,
    Customer,
    Plan,
    BillingCycle,
)

from app.schemas import (
    SubscriptionResponse,
    SubscriptionDetailsResponse,
    SubscriptionBillingDetails,
)


# ============================================================
# List Subscriptions
# ============================================================

def list_subscriptions(
    db: Session,
    search: str | None = None,
    status: str | None = None,
    customer_id: int | None = None,
    plan_id: int | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[Subscription]:

    query = (
        select(Subscription)
        .join(
            Customer,
            Customer.id == Subscription.customer_id,
        )
        .join(
            Plan,
            Plan.id == Subscription.plan_id,
        )
    )

    if search:

        search = search.strip()

        if search:

            conditions = [
                Customer.name.icontains(
                    search,
                    autoescape=True,
                ),

                Customer.email.icontains(
                    search,
                    autoescape=True,
                ),

                Plan.name.icontains(
                    search,
                    autoescape=True,
                ),
            ]

            if search.isdecimal() and len(search) <= 10:
                conditions.append(
                    Subscription.id == int(search)
                )

            query = query.where(
                or_(*conditions)
            )

    if status is not None:

        valid_statuses = (
            "trial",
            "active",
            "past_due",
            "paused",
            "cancelled",
        )

        if status not in valid_statuses:
            raise HTTPException(
                status_code=422,
                detail="Invalid subscription status",
            )

        query = query.where(
            Subscription.status == status
        )

    if customer_id is not None:
        query = query.where(
            Subscription.customer_id == customer_id
        )

    if plan_id is not None:
        query = query.where(
            Subscription.plan_id == plan_id
        )

    query = (
        query
        .order_by(
            Subscription.created_at.desc(),
            Subscription.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    return list(
        db.scalars(query).all()
    )


# ============================================================
# Retrieve Subscription Details
# ============================================================

def get_subscription_details(
    db: Session,
    subscription_id: int,
) -> SubscriptionDetailsResponse:

    subscription = db.get(
        Subscription,
        subscription_id,
    )

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

    customer = db.get(
        Customer,
        subscription.customer_id,
    )

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription customer not found",
        )

    plan = db.get(
        Plan,
        subscription.plan_id,
    )

    if plan is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription plan not found",
        )

    today = datetime.now(
        timezone.utc
    ).date()

    billing_cycle = db.scalar(
        select(BillingCycle)
        .where(
            BillingCycle.subscription_id
            == subscription_id,

            BillingCycle.status == "pending",

            BillingCycle.cycle_start_date <= today,

            BillingCycle.renewal_date > today,
        )
        .order_by(
            BillingCycle.cycle_start_date.desc()
        )
        .limit(1)
    )

    billing_details = None

    if billing_cycle is not None:

        total_days = (
            billing_cycle.renewal_date
            - billing_cycle.cycle_start_date
        ).days

        remaining_days = max(
            0,
            (
                billing_cycle.renewal_date - today
            ).days,
        )

        billing_details = SubscriptionBillingDetails(
            billing_cycle_id=billing_cycle.id,

            cycle_start_date=(
                billing_cycle.cycle_start_date
            ),

            cycle_end_date=(
                billing_cycle.cycle_end_date
            ),

            renewal_date=billing_cycle.renewal_date,

            total_days=total_days,

            remaining_days=remaining_days,

            status=billing_cycle.status,
        )

    subscription_data = (
        SubscriptionResponse
        .model_validate(subscription)
        .model_dump()
    )

    return SubscriptionDetailsResponse(
        **subscription_data,

        customer_name=customer.name,

        customer_email=customer.email,

        company_name=customer.company_name,

        plan_name=plan.name,

        plan_price=plan.price,

        billing_interval=plan.billing_interval,

        plan_archived=plan.archived,

        billing_cycle=billing_details,
    )