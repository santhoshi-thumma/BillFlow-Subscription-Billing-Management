from fastapi import (
    APIRouter,
    Depends,
    status
)
from sqlalchemy.orm import Session
from fastapi import Path

from app.schemas import SubscriptionHistoryResponse

from app.services import customer_history_service
from app.database import get_db
from app.models import User
from app.routers.auth import require_admin

from app.schemas import (
    SubscriptionCreate,
    SubscriptionStatusUpdate,
    SubscriptionResponse
)

from app.services.subscription_service import (
    create_subscription,
    change_subscription_status
)
from app.schemas import (
    ProrationPlanChangeRequest,
    ProrationPreviewRequest,
    ProrationPreviewResponse,
    ProrationAdjustmentResponse,
)

from fastapi import Query, Path

from app.services.subscription_service import (
    SubscriptionStatus,
)

from app.services.proration_service import (
    execute_plan_change,
    preview_plan_change,
    get_plan_change_history,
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
    current_user: User = Depends(require_admin)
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
    current_user: User = Depends(require_admin)
):
    return change_subscription_status(
        db=db,
        subscription_id=subscription_id,
        new_status=data.status,
        performed_by=current_user.email
    )


# CHANGE SUBSCRIPTION PLAN WITH PRORATION

@router.post(
    "/{subscription_id}/change-plan",
    response_model=SubscriptionResponse,
    summary="Change subscription plan with proration",
)
def change_plan(
    subscription_id: int,
    data: ProrationPlanChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
        return execute_plan_change(
        db=db,
        subscription_id=subscription_id,
        new_plan_id=data.new_plan_id,
        performed_by=current_user.email,
        request_id=data.request_id,
        expected_old_plan_id=data.expected_old_plan_id,
        expected_net_amount=data.expected_net_amount,
        expected_effective_date=data.expected_effective_date,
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
    current_user: User = Depends(require_admin)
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
    current_user: User = Depends(require_admin)
):
    return change_subscription_status(
        db=db,
        subscription_id=subscription_id,
        new_status=SubscriptionStatus.CANCELLED,
        performed_by=current_user.email
    )
# ============================================================
# PRORATION PREVIEW API
# ============================================================

@router.post(
    "/{subscription_id}/proration-preview",
    response_model=ProrationPreviewResponse,
    summary="Preview subscription plan change",
    description=(
        "Calculate financial adjustments before "
        "confirming a subscription upgrade or downgrade."
    ),
)
def preview_subscription_plan_change(
    data: ProrationPreviewRequest,
    subscription_id: int = Path(..., gt=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return preview_plan_change(
        db=db,
        subscription_id=subscription_id,
        new_plan_id=data.new_plan_id,
    )


# ============================================================
# PLAN CHANGE HISTORY API
# ============================================================

@router.get(
    "/{subscription_id}/plan-changes",
    response_model=list[ProrationAdjustmentResponse],
    summary="Get subscription plan change history",
    description=(
        "Retrieve historical proration adjustments "
        "for a subscription."
    ),
)
def subscription_plan_change_history(
    subscription_id: int = Path(..., gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return get_plan_change_history(
        db=db,
        subscription_id=subscription_id,
        skip=skip,
        limit=limit,
    )
# ============================================================
# Subscription Retrieval APIs
# ============================================================

from app.schemas import SubscriptionDetailsResponse

from app.services.subscription_query_service import (
    list_subscriptions,
    get_subscription_details,
)


@router.get(
    "",
    response_model=list[SubscriptionResponse],
    summary="List customer subscriptions",
)
def retrieve_subscriptions(
    search: str | None = Query(
        default=None,
        max_length=100,
    ),

    status: str | None = Query(default=None),

    customer_id: int | None = Query(
        default=None,
        gt=0,
    ),

    plan_id: int | None = Query(
        default=None,
        gt=0,
    ),

    skip: int = Query(
        default=0,
        ge=0,
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin),
):
    return list_subscriptions(
        db=db,
        search=search,
        status=status,
        customer_id=customer_id,
        plan_id=plan_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{subscription_id}",
    response_model=SubscriptionDetailsResponse,
    summary="Get complete subscription details",
)
def retrieve_subscription_details(
    subscription_id: int = Path(..., gt=0),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin),
):
    return get_subscription_details(
        db=db,
        subscription_id=subscription_id,
    )

# ============================================================
# SUBSCRIPTION CHANGE HISTORY API
# ============================================================

@router.get(
    "/{subscription_id}/history",
    response_model=SubscriptionHistoryResponse,
    status_code=200,
    summary="Get subscription change history",
    description=(
        "Returns the current subscription details, "
        "historical plan changes, proration adjustments "
        "and associated billing timeline events. "
        "Requires administrator privileges."
    ),
    responses={
        401: {
            "description": "Authentication required"
        },
        403: {
            "description": "Administrator privileges required"
        },
        404: {
            "description": "Subscription not found"
        },
        422: {
            "description": "Invalid subscription ID"
        }
    }
)
def get_subscription_history(
    subscription_id: int = Path(
        ...,
        gt=0,
        description="Unique subscription identifier"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):

    return customer_history_service.get_subscription_history(
        db=db,
        subscription_id=subscription_id
    )
