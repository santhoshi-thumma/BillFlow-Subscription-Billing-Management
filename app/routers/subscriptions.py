from fastapi import (
    APIRouter,
    Depends,
    status
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user

from app.schemas import (
    SubscriptionCreate,
    SubscriptionStatusUpdate,
    SubscriptionResponse
)

from app.services.subscription_service import (
    create_subscription,
    change_subscription_status
)
from app.schemas import SubscriptionPlanChange

from app.services.subscription_service import (
    SubscriptionStatus,
    change_subscription_plan
)
from fastapi import HTTPException
from sqlalchemy import select
from app.models import Subscription

router = APIRouter(
    prefix="/subscriptions",
    tags=["Subscriptions"]
)


# CREATE SUBSCRIPTION
@router.post(
    "",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a customer subscription"
)
def register_subscription(
    data: SubscriptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return create_subscription(
        db=db,
        customer_id=data.customer_id,
        plan_id=data.plan_id,
        performed_by=current_user.email
    )


# UPDATE SUBSCRIPTION STATUS
@router.patch(
    "/{subscription_id}/status",
    response_model=SubscriptionResponse,
    summary="Change subscription status"
)
def update_subscription_status(
    subscription_id: int,
    data: SubscriptionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return change_subscription_status(
        db=db,
        subscription_id=subscription_id,
        new_status=data.status,
        performed_by=current_user.email
    )


@router.post(
    "/{subscription_id}/change-plan",
    response_model=SubscriptionResponse,
    summary="Change subscription plan"
)
def change_plan(
    subscription_id: int,
    data: SubscriptionPlanChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return change_subscription_plan(
        db=db,
        subscription_id=subscription_id,
        new_plan_id=data.plan_id,
        performed_by=current_user.email
    )
# Task 8 - Pause Subscription

@router.post(
    "/{subscription_id}/pause",
    response_model=SubscriptionResponse,
    summary="Pause a subscription"
)
def pause_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return change_subscription_status(
        db=db,
        subscription_id=subscription_id,
        new_status=SubscriptionStatus.PAUSED,
        performed_by=current_user.email
    )
# Task 8 - Resume Subscription

@router.post(
    "/{subscription_id}/resume",
    response_model=SubscriptionResponse,
    summary="Resume a paused subscription"
)
def resume_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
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

    if subscription.status != "paused":
        raise HTTPException(
            status_code=409,
            detail="Only paused subscriptions can be resumed"
        )

    return change_subscription_status(
        db=db,
        subscription_id=subscription_id,
        new_status=SubscriptionStatus.ACTIVE,
        performed_by=current_user.email
    )
# Task 8 - Cancel Subscription

@router.post(
    "/{subscription_id}/cancel",
    response_model=SubscriptionResponse,
    summary="Cancel a subscription"
)
def cancel_subscription(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return change_subscription_status(
        db=db,
        subscription_id=subscription_id,
        new_status=SubscriptionStatus.CANCELLED,
        performed_by=current_user.email
    )