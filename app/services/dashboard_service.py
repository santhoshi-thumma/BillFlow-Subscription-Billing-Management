
"""
BillFlow - Business Analytics Service
Milestone 3 - Task 1
"""

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from app.models import (
    Customer,
    Plan,
    Subscription,
    Invoice,
    Payment,
    AuditLog,
)

from app.schemas import (
    DashboardSummaryResponse,
    RevenueByPlanResponse,
    SubscriptionMetricsResponse,
    DashboardActivityResponse,
)


MONEY_PRECISION = Decimal("0.01")


# ============================================================
# FINANCIAL UTILITIES
# ============================================================

def round_decimal(value) -> Decimal:
    return Decimal(
        str(value if value is not None else 0)
    ).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )


def calculate_percentage(
    numerator: int,
    denominator: int,
) -> Decimal:

    if denominator == 0:
        return Decimal("0.00")

    return round_decimal(
        Decimal(numerator)
        / Decimal(denominator)
        * Decimal("100")
    )


# ============================================================
# SUBSCRIPTION STATUS COUNTS
# ============================================================

def get_subscription_counts(db: Session) -> dict:

    counts = {
        "active": 0,
        "trial": 0,
        "past_due": 0,
        "paused": 0,
        "cancelled": 0,
    }

    statement = (
        select(
            Subscription.status,
            func.count(Subscription.id),
        )
        .group_by(Subscription.status)
    )

    rows = db.execute(statement).all()

    for status, count in rows:
        counts[status] = int(count)

    return counts


# ============================================================
# TRIAL CONVERSION ANALYTICS
# ============================================================

def get_trial_conversion(db: Session) -> dict:

    trial_ids = set()
    converted_ids = set()

    subscriptions = db.execute(
        select(
            Subscription.id,
            Subscription.status,
            Subscription.trial_end_date,
        )
    ).all()

    for subscription in subscriptions:

        if (
            subscription.status == "trial"
            or subscription.trial_end_date is not None
        ):
            trial_ids.add(subscription.id)

    logs = db.execute(
        select(
            AuditLog.entity_id,
            AuditLog.old_value,
            AuditLog.new_value,
        )
        .where(
            AuditLog.entity_type == "subscription"
        )
        .order_by(AuditLog.id)
    ).all()

    for log in logs:

        old_value = log.old_value or {}
        new_value = log.new_value or {}

        if not isinstance(old_value, dict):
            old_value = {}

        if not isinstance(new_value, dict):
            new_value = {}

        old_status = old_value.get("status")
        new_status = new_value.get("status")

        if (
            old_status == "trial"
            or new_status == "trial"
        ):
            trial_ids.add(log.entity_id)

        if (
            old_status == "trial"
            and new_status == "active"
        ):
            converted_ids.add(log.entity_id)

    total_trials = len(trial_ids)

    converted_trials = len(
        converted_ids.intersection(trial_ids)
    )

    conversion_rate = (
        calculate_percentage(
            converted_trials,
            total_trials,
        )
        if total_trials > 0
        else None
    )

    return {
        "total_trials": total_trials,
        "converted_trials": converted_trials,
        "trial_conversion_rate": conversion_rate,
    }


# ============================================================
# MONTHLY RECURRING REVENUE
# ============================================================

def monthly_plan_price():

    return case(
        (
            Plan.billing_interval == "yearly",
            Plan.price / Decimal("12"),
        ),
        else_=Plan.price,
    )


def get_monthly_recurring_revenue(
    db: Session,
) -> Decimal:

    statement = (
        select(
            func.coalesce(
                func.sum(monthly_plan_price()),
                0,
            )
        )
        .select_from(Subscription)
        .join(
            Plan,
            Subscription.plan_id == Plan.id,
        )
        .where(
            Subscription.status == "active"
        )
    )

    return round_decimal(db.scalar(statement))


# ============================================================
# REVENUE BY PLAN
# ============================================================

def get_revenue_by_plan(
    db: Session,
) -> list[RevenueByPlanResponse]:

    revenue = func.sum(
        monthly_plan_price()
    ).label("revenue")

    statement = (
        select(
            Plan.id.label("plan_id"),
            Plan.name.label("plan"),
            Plan.billing_interval,
            func.count(
                Subscription.id
            ).label("active_subscriptions"),
            revenue,
        )
        .select_from(Subscription)
        .join(
            Plan,
            Subscription.plan_id == Plan.id,
        )
        .where(
            Subscription.status == "active"
        )
        .group_by(
            Plan.id,
            Plan.name,
            Plan.billing_interval,
        )
        .order_by(
            revenue.desc(),
            Plan.id,
        )
    )

    rows = db.execute(statement).all()

    return [
        RevenueByPlanResponse(
            plan_id=row.plan_id,
            plan=row.plan,
            billing_interval=row.billing_interval,
            active_subscriptions=int(
                row.active_subscriptions
            ),
            revenue=round_decimal(row.revenue),
            currency="INR",
        )
        for row in rows
    ]


# ============================================================
# SUBSCRIPTION METRICS
# ============================================================

def get_subscription_metrics(
    db: Session,
) -> SubscriptionMetricsResponse:

    counts = get_subscription_counts(db)

    total = sum(counts.values())

    churn_rate = calculate_percentage(
        counts["cancelled"],
        total,
    )

    trial_metrics = get_trial_conversion(db)

    return SubscriptionMetricsResponse(
        total=total,
        active=counts["active"],
        trial=counts["trial"],
        past_due=counts["past_due"],
        paused=counts["paused"],
        cancelled=counts["cancelled"],
        churn_rate=churn_rate,
        **trial_metrics,
    )


# ============================================================
# PAYMENT FINANCIAL METRICS
# ============================================================

def get_financial_metrics(db: Session) -> dict:

    statement = select(

        func.coalesce(
            func.sum(Payment.amount).filter(
                Payment.status.in_(
                    ["success", "refunded"]
                )
            ),
            0,
        ).label("total_collected"),

        func.coalesce(
            func.sum(Payment.amount).filter(
                Payment.status == "refunded"
            ),
            0,
        ).label("total_refunded"),
    )

    result = db.execute(statement).one()

    collected = round_decimal(
        result.total_collected
    )

    refunded = round_decimal(
        result.total_refunded
    )

    outstanding_statement = (
        select(
            func.coalesce(
                func.sum(Invoice.total_amount),
                0,
            )
        )
        .where(
            Invoice.status.in_(
                ["unpaid", "failed"]
            )
        )
    )

    outstanding = round_decimal(
        db.scalar(outstanding_statement)
    )

    return {
        "total_collected": collected,
        "total_refunded": refunded,
        "net_collected": round_decimal(
            collected - refunded
        ),
        "outstanding_amount": outstanding,
    }


# ============================================================
# DASHBOARD SUMMARY
# ============================================================

def get_dashboard_summary(
    db: Session,
) -> DashboardSummaryResponse:

    total_customers = db.scalar(
        select(func.count(Customer.id))
    ) or 0

    total_plans = db.scalar(
        select(func.count(Plan.id))
        .where(Plan.archived.is_(False))
    ) or 0

    metrics = get_subscription_metrics(db)

    mrr = get_monthly_recurring_revenue(db)

    arr = round_decimal(
        mrr * Decimal("12")
    )

    financial = get_financial_metrics(db)

    return DashboardSummaryResponse(
        total_customers=int(total_customers),
        total_subscriptions=metrics.total,
        active_subscriptions=metrics.active,
        cancelled_subscriptions=metrics.cancelled,
        total_plans=int(total_plans),
        mrr=mrr,
        arr=arr,
        churn_rate=metrics.churn_rate,
        trial_conversion_rate=(
            metrics.trial_conversion_rate
        ),
        total_trials=metrics.total_trials,
        converted_trials=metrics.converted_trials,
        currency="INR",
        **financial,
    )


# ============================================================
# RECENT BUSINESS ACTIVITY
# ============================================================

def get_recent_activity(
    db: Session,
    limit: int = 10,
) -> list[DashboardActivityResponse]:

    statement = (
        select(AuditLog)
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc(),
        )
        .limit(limit)
    )

    logs = db.scalars(statement).all()

    return [
        DashboardActivityResponse(
            id=log.id,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            action=log.action,
            performed_by=log.performed_by,
            created_at=log.created_at,
        )
        for log in logs
    ]
