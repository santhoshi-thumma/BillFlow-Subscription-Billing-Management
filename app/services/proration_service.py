"""
BillFlow - Subscription Billing Management

Milestone 2 - Task 2
Proration Calculation Service

Calculates fair financial adjustments for subscription
upgrades and downgrades during an existing billing cycle.
"""

from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Subscription,
    Plan,
    BillingCycle,
    Invoice,
    ProrationAdjustment,
)

from app.schemas import (
    ProrationAdjustmentType,
    ProrationPreviewResponse,
)


MONEY_PRECISION = Decimal("0.01")
ZERO_AMOUNT = Decimal("0.00")


# ============================================================
# Money Formatting
# ============================================================

def round_money(amount: Decimal) -> Decimal:
    """Round financial amounts to two decimal places."""

    return amount.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )


# ============================================================
# Adjustment Type
# ============================================================

def determine_adjustment_type(
    old_plan_price: Decimal,
    new_plan_price: Decimal,
) -> ProrationAdjustmentType:

    if new_plan_price > old_plan_price:
        return ProrationAdjustmentType.UPGRADE

    if new_plan_price < old_plan_price:
        return ProrationAdjustmentType.DOWNGRADE

    return ProrationAdjustmentType.LATERAL


# ============================================================
# Proration Calculation Engine
# ============================================================

def calculate_proration(
    old_plan_price: Decimal,
    new_plan_price: Decimal,
    total_days: int,
    remaining_days: int,
) -> dict:

    old_plan_price = Decimal(str(old_plan_price))
    new_plan_price = Decimal(str(new_plan_price))

    if (
        not old_plan_price.is_finite()
        or not new_plan_price.is_finite()
    ):
        raise ValueError("Plan prices must be finite")

    if old_plan_price < 0 or new_plan_price < 0:
        raise ValueError("Plan prices cannot be negative")

    if total_days <= 0:
        raise ValueError(
            "Total billing days must be greater than zero"
        )

    if remaining_days < 0:
        raise ValueError(
            "Remaining days cannot be negative"
        )

    if remaining_days > total_days:
        raise ValueError(
            "Remaining days cannot exceed total billing days"
        )

    remaining_ratio = (
        Decimal(remaining_days) / Decimal(total_days)
    )

    credit_amount = round_money(
        old_plan_price * remaining_ratio
    )

    charge_amount = round_money(
        new_plan_price * remaining_ratio
    )

    net_amount = round_money(
        charge_amount - credit_amount
    )

    amount_due = max(
        net_amount,
        ZERO_AMOUNT,
    )

    customer_credit = max(
        -net_amount,
        ZERO_AMOUNT,
    )

    adjustment_type = determine_adjustment_type(
        old_plan_price,
        new_plan_price,
    )

    return {
        "credit_amount": credit_amount,
        "charge_amount": charge_amount,
        "net_amount": net_amount,
        "amount_due": amount_due,
        "customer_credit": customer_credit,
        "adjustment_type": adjustment_type,
    }


# ============================================================
# Billing Cycle Day Calculation
# ============================================================

def calculate_billing_days(
    cycle_start_date: date,
    renewal_date: date,
    effective_date: date,
) -> tuple[int, int]:

    total_days = (
        renewal_date - cycle_start_date
    ).days

    if total_days <= 0:
        raise ValueError("Invalid billing cycle duration")

    if effective_date < cycle_start_date:
        raise ValueError(
            "Effective date cannot precede the billing cycle"
        )

    if effective_date >= renewal_date:
        raise ValueError(
            "The current billing cycle has expired"
        )

    remaining_days = (
        renewal_date - effective_date
    ).days

    return total_days, remaining_days


# ============================================================
# Proration Preview
# ============================================================

def preview_plan_change(
    db: Session,
    subscription_id: int,
    new_plan_id: int,
    effective_date: date | None = None,
    *,
    lock_records: bool = False,
) -> ProrationPreviewResponse:

    if effective_date is None:
        effective_date = datetime.now(
            timezone.utc
        ).date()

    # --------------------------------------------------------
    # 1. Retrieve subscription
    # --------------------------------------------------------

    subscription_query = select(Subscription).where(
        Subscription.id == subscription_id
    )

    if lock_records:
        subscription_query = (
            subscription_query.with_for_update()
            .execution_options(populate_existing=True)
        )

    subscription = db.scalar(subscription_query)

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

    if subscription.status != "active":
        raise HTTPException(
            status_code=409,
            detail=(
                "Proration is available only for "
                "active subscriptions"
            ),
        )

    # --------------------------------------------------------
    # 2. Validate selected plan
    # --------------------------------------------------------

    if subscription.plan_id == new_plan_id:
        raise HTTPException(
            status_code=409,
            detail=(
                "Subscription already uses the selected plan"
            ),
        )

    plan_query = (
        select(Plan)
        .where(
            Plan.id.in_(
                [subscription.plan_id, new_plan_id]
            )
        )
        .order_by(Plan.id)
    )

    if lock_records:
        plan_query = (
            plan_query.with_for_update()
            .execution_options(populate_existing=True)
        )

    plans = {
        plan.id: plan
        for plan in db.scalars(plan_query).all()
    }

    old_plan = plans.get(subscription.plan_id)
    new_plan = plans.get(new_plan_id)

    if old_plan is None:
        raise HTTPException(
            status_code=404,
            detail="Current subscription plan not found",
        )

    if new_plan is None:
        raise HTTPException(
            status_code=404,
            detail="Selected plan not found",
        )

    if new_plan.archived:
        raise HTTPException(
            status_code=409,
            detail="Cannot change to an archived plan",
        )

    if (
        old_plan.billing_interval
        != new_plan.billing_interval
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Mid-cycle plan changes require the same "
                "billing interval"
            ),
        )

    # --------------------------------------------------------
    # 3. Retrieve current billing cycle
    # --------------------------------------------------------

    cycle_query = (
        select(BillingCycle)
        .where(
            BillingCycle.subscription_id == subscription_id,
            BillingCycle.status == "pending",
            BillingCycle.cycle_start_date <= effective_date,
            BillingCycle.renewal_date > effective_date,
        )
        .order_by(
            BillingCycle.cycle_start_date.desc()
        )
        .limit(1)
    )

    if lock_records:
        cycle_query = (
            cycle_query.with_for_update()
            .execution_options(populate_existing=True)
        )

    billing_cycle = db.scalar(cycle_query)

    if billing_cycle is None:
        raise HTTPException(
            status_code=409,
            detail="No current billing cycle found",
        )

    # --------------------------------------------------------
    # 4. Retrieve original invoice
    # --------------------------------------------------------

    invoice_query = select(Invoice).where(
        Invoice.billing_cycle_id == billing_cycle.id,
        Invoice.subscription_id == subscription_id,
        Invoice.customer_id == subscription.customer_id,
    )

    if lock_records:
        invoice_query = (
            invoice_query.with_for_update()
            .execution_options(populate_existing=True)
        )

    invoice = db.scalar(invoice_query)

    if invoice is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "Generate an invoice for the current "
                "billing cycle before changing plans"
            ),
        )

    if invoice.status not in ("paid", "unpaid"):
        raise HTTPException(
            status_code=409,
            detail="Current invoice is not eligible for proration",
        )

    if invoice.billing_interval != new_plan.billing_interval:
        raise HTTPException(
            status_code=409,
            detail="Selected plan conflicts with the billed interval",
        )

    # --------------------------------------------------------
    # 5. Retrieve historical plan price
    # --------------------------------------------------------

    latest_adjustment = db.scalar(
        select(ProrationAdjustment)
        .where(
            ProrationAdjustment.subscription_id
            == subscription_id,

            ProrationAdjustment.billing_cycle_id
            == billing_cycle.id,
        )
        .order_by(
            ProrationAdjustment.created_at.desc(),
            ProrationAdjustment.id.desc(),
        )
        .limit(1)
    )

    if latest_adjustment is not None:

        if latest_adjustment.new_plan_id != subscription.plan_id:
            raise HTTPException(
                status_code=409,
                detail="Subscription plan history is inconsistent",
            )

        old_plan_price = Decimal(
            latest_adjustment.new_plan_price
        )

        old_plan_name = latest_adjustment.new_plan_name

    else:

        old_plan_price = Decimal(invoice.subtotal)
        old_plan_name = invoice.plan_name

    new_plan_price = Decimal(new_plan.price)

    # --------------------------------------------------------
    # 6. Calculate remaining billing days
    # --------------------------------------------------------

    try:

        total_days, remaining_days = calculate_billing_days(
            cycle_start_date=billing_cycle.cycle_start_date,
            renewal_date=billing_cycle.renewal_date,
            effective_date=effective_date,
        )

        amounts = calculate_proration(
            old_plan_price=old_plan_price,
            new_plan_price=new_plan_price,
            total_days=total_days,
            remaining_days=remaining_days,
        )

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    # --------------------------------------------------------
    # 7. Return financial preview
    # --------------------------------------------------------

    return ProrationPreviewResponse(
        subscription_id=subscription.id,
        billing_cycle_id=billing_cycle.id,
        invoice_id=invoice.id,

        old_plan_id=old_plan.id,
        old_plan_name=old_plan_name,
        old_plan_price=old_plan_price,

        new_plan_id=new_plan.id,
        new_plan_name=new_plan.name,
        new_plan_price=new_plan_price,

        billing_interval=new_plan.billing_interval,

        cycle_start_date=billing_cycle.cycle_start_date,
        cycle_end_date=billing_cycle.cycle_end_date,
        renewal_date=billing_cycle.renewal_date,
        effective_date=effective_date,

        total_days=total_days,
        remaining_days=remaining_days,

        **amounts,
    )
# ============================================================
# Transactional Plan Change Service
# Milestone 2 - Task 2
# ============================================================

from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.models import AuditLog

from app.services.subscription_service import (
    change_subscription_plan,
)


def execute_plan_change(
    db: Session,
    subscription_id: int,
    new_plan_id: int,
    performed_by: str,
    request_id: str | None = None,
    expected_old_plan_id: int | None = None,
    expected_net_amount: Decimal | None = None,
    expected_effective_date: date | None = None,
) -> Subscription:
    """
    Execute a subscription plan change.

    Active subscriptions receive a financial proration
    adjustment. Trial subscriptions retain their existing
    non-financial plan change behaviour.
    """

    request_id = request_id or uuid4().hex

    try:

        # ----------------------------------------------------
        # 1. Lock subscription
        # ----------------------------------------------------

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
                detail="Subscription not found",
            )

        # ----------------------------------------------------
        # 2. Prevent duplicate financial adjustments
        # ----------------------------------------------------

        existing_adjustment = db.scalar(
            select(ProrationAdjustment)
            .where(
                ProrationAdjustment.request_id
                == request_id
            )
        )

        if existing_adjustment is not None:

            if (
                existing_adjustment.subscription_id
                != subscription_id

                or existing_adjustment.new_plan_id
                != new_plan_id

                or existing_adjustment.performed_by
                != performed_by
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Request ID has already been "
                        "used for another operation"
                    ),
                )

            # Return current subscription without
            # creating another financial adjustment.

            db.commit()

            return subscription

        # ----------------------------------------------------
        # 3. Validate subscription status
        # ----------------------------------------------------

        if subscription.status not in (
            "trial",
            "active",
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Only trial or active subscriptions "
                    "can change plans"
                ),
            )

        # ----------------------------------------------------
        # 4. Preserve trial subscription behaviour
        # ----------------------------------------------------

        if subscription.status == "trial":

            return change_subscription_plan(
                db=db,
                subscription_id=subscription_id,
                new_plan_id=new_plan_id,
                performed_by=performed_by,
            )

        # ----------------------------------------------------
        # 5. Calculate active subscription proration
        # ----------------------------------------------------

        preview = preview_plan_change(
            db=db,
            subscription_id=subscription_id,
            new_plan_id=new_plan_id,
            lock_records=True,
        )
                # Verify that the reviewed preview is still valid.

        if expected_old_plan_id is not None:

            if (
                preview.old_plan_id
                != expected_old_plan_id

                or preview.net_amount
                != expected_net_amount

                or preview.effective_date
                != expected_effective_date
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Proration preview has changed. "
                        "Please generate a new preview "
                        "before confirming."
                    ),
                )

        # ----------------------------------------------------
        # 6. Create financial adjustment
        # ----------------------------------------------------

        adjustment = ProrationAdjustment(
            subscription_id=subscription.id,

            billing_cycle_id=preview.billing_cycle_id,
            invoice_id=preview.invoice_id,

            old_plan_id=preview.old_plan_id,
            new_plan_id=preview.new_plan_id,

            old_plan_name=preview.old_plan_name,
            new_plan_name=preview.new_plan_name,

            old_plan_price=preview.old_plan_price,
            new_plan_price=preview.new_plan_price,

            total_days=preview.total_days,
            remaining_days=preview.remaining_days,

            credit_amount=preview.credit_amount,
            charge_amount=preview.charge_amount,
            net_amount=preview.net_amount,

            adjustment_type=preview.adjustment_type.value,

            request_id=request_id,
            effective_date=preview.effective_date,

            performed_by=performed_by,
        )

        db.add(adjustment)

        # Obtain adjustment ID without committing.

        db.flush()

        # ----------------------------------------------------
        # 7. Update subscription
        # ----------------------------------------------------

        old_plan_id = subscription.plan_id

        subscription.plan_id = new_plan_id

        # ----------------------------------------------------
        # 8. Generate detailed audit log
        # ----------------------------------------------------

        audit_log = AuditLog(
            entity_type="subscription",

            entity_id=subscription.id,

            action="plan_changed",

            old_value={
                "plan_id": old_plan_id,
                "plan_name": preview.old_plan_name,
                "plan_price": str(
                    preview.old_plan_price
                ),
            },

            new_value={
                "plan_id": new_plan_id,
                "plan_name": preview.new_plan_name,
                "plan_price": str(
                    preview.new_plan_price
                ),

                "proration_adjustment_id": adjustment.id,

                "billing_cycle_id": preview.billing_cycle_id,
                "invoice_id": preview.invoice_id,

                "adjustment_type": (
                    preview.adjustment_type.value
                ),

                "total_days": preview.total_days,
                "remaining_days": preview.remaining_days,

                "credit_amount": str(
                    preview.credit_amount
                ),

                "charge_amount": str(
                    preview.charge_amount
                ),

                "net_amount": str(
                    preview.net_amount
                ),

                "amount_due": str(
                    preview.amount_due
                ),

                "customer_credit": str(
                    preview.customer_credit
                ),

                "effective_date": (
                    preview.effective_date.isoformat()
                ),

                "request_id": request_id,
                "currency": "INR",
            },

            performed_by=performed_by,
        )

        db.add(audit_log)

        # ----------------------------------------------------
        # 9. Commit all changes together
        # ----------------------------------------------------

        db.commit()

        db.refresh(subscription)

        return subscription

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "Plan change conflict. "
                "Please verify the request and try again."
            ),
        ) from error

    except Exception:

        db.rollback()

        raise
# ============================================================
# Plan Change History Service
# ============================================================

def get_plan_change_history(
    db: Session,
    subscription_id: int,
    skip: int = 0,
    limit: int = 50,
) -> list[ProrationAdjustment]:
    """
    Retrieve historical financial adjustments for
    a subscription, ordered from newest to oldest.
    """

    subscription = db.get(
        Subscription,
        subscription_id,
    )

    if subscription is None:
        raise HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

    query = (
        select(ProrationAdjustment)
        .where(
            ProrationAdjustment.subscription_id
            == subscription_id
        )
        .order_by(
            ProrationAdjustment.created_at.desc(),
            ProrationAdjustment.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    return list(
        db.scalars(query).all()
    )
