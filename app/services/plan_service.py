from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Plan, Subscription, AuditLog
from app.schemas import PlanCreate, PlanUpdate


def plan_snapshot(plan: Plan) -> dict:
    """Convert plan details into audit-friendly data."""

    return {
        "name": plan.name,
        "price": str(plan.price),
        "billing_interval": plan.billing_interval,
        "trial_days": plan.trial_days,
        "features": plan.features,
        "archived": plan.archived
    }


def record_audit(
    db: Session,
    plan_id: int,
    action: str,
    performed_by: str,
    old_value: dict | None = None,
    new_value: dict | None = None
):
    """Record plan management activities."""

    audit = AuditLog(
        entity_type="plan",
        entity_id=plan_id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        performed_by=performed_by
    )

    db.add(audit)


def get_plan(db: Session, plan_id: int) -> Plan:
    """Retrieve and lock a plan for modification."""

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

    return plan


# CREATE PLAN
def create_plan(
    db: Session,
    data: PlanCreate,
    performed_by: str
) -> Plan:

    plan = Plan(
        **data.model_dump(),
        archived=False
    )

    try:
        db.add(plan)
        db.flush()

        record_audit(
            db=db,
            plan_id=plan.id,
            action="created",
            performed_by=performed_by,
            new_value=plan_snapshot(plan)
        )

        db.commit()
        db.refresh(plan)

        return plan

    except Exception:
        db.rollback()
        raise


# LIST PLANS
def list_plans(
    db: Session,
    include_archived: bool = False,
    search: str | None = None
) -> list[Plan]:

    query = select(Plan)

    if not include_archived:
        query = query.where(
            Plan.archived.is_(False)
        )

    if search:
        query = query.where(
            Plan.name.icontains(
                search,
                autoescape=True
            )
        )

    query = query.order_by(Plan.id)

    return list(db.scalars(query).all())


# UPDATE PLAN
def update_plan(
    db: Session,
    plan_id: int,
    data: PlanUpdate,
    performed_by: str
) -> Plan:

    plan = get_plan(db, plan_id)

    if plan.archived:
        raise HTTPException(
            status_code=409,
            detail="Archived plans cannot be updated"
        )

    old_value = plan_snapshot(plan)

    for field, value in data.model_dump().items():
        setattr(plan, field, value)

    try:
        record_audit(
            db=db,
            plan_id=plan.id,
            action="updated",
            performed_by=performed_by,
            old_value=old_value,
            new_value=plan_snapshot(plan)
        )

        db.commit()
        db.refresh(plan)

        return plan

    except Exception:
        db.rollback()
        raise


# ARCHIVE PLAN
def archive_plan(
    db: Session,
    plan_id: int,
    performed_by: str
) -> Plan:

    plan = get_plan(db, plan_id)

    if plan.archived:
        return plan

    old_value = plan_snapshot(plan)

    plan.archived = True

    try:
        record_audit(
            db=db,
            plan_id=plan.id,
            action="archived",
            performed_by=performed_by,
            old_value=old_value,
            new_value=plan_snapshot(plan)
        )

        db.commit()
        db.refresh(plan)

        return plan

    except Exception:
        db.rollback()
        raise


# DELETE PLAN
def delete_plan(
    db: Session,
    plan_id: int,
    performed_by: str
) -> None:

    plan = get_plan(db, plan_id)

    existing_subscription = db.scalar(
        select(Subscription.id)
        .where(Subscription.plan_id == plan_id)
        .limit(1)
    )

    if existing_subscription is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "This plan is linked to subscriptions. "
                "Archive the plan instead."
            )
        )

    old_value = plan_snapshot(plan)

    try:
        record_audit(
            db=db,
            plan_id=plan.id,
            action="deleted",
            performed_by=performed_by,
            old_value=old_value
        )

        db.delete(plan)
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Plan is referenced by other records"
        )

    except Exception:
        db.rollback()
        raise