
"""
BillFlow - Dashboard API
Milestone 3 - Task 1
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user

from app.schemas import (
    DashboardSummaryResponse,
    RevenueByPlanResponse,
    SubscriptionMetricsResponse,
    DashboardActivityResponse,
)

from app.services.dashboard_service import (
    get_dashboard_summary,
    get_revenue_by_plan,
    get_subscription_metrics,
    get_recent_activity,
)


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard Analytics"],
)


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
    summary="Retrieve business dashboard summary",
)
def dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_dashboard_summary(db)


@router.get(
    "/revenue-by-plan",
    response_model=list[RevenueByPlanResponse],
    summary="Retrieve monthly revenue by plan",
)
def revenue_by_plan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_revenue_by_plan(db)


@router.get(
    "/subscription-metrics",
    response_model=SubscriptionMetricsResponse,
    summary="Retrieve subscription lifecycle metrics",
)
def subscription_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_subscription_metrics(db)


@router.get(
    "/recent-activity",
    response_model=list[DashboardActivityResponse],
    summary="Retrieve recent business activity",
)
def recent_activity(
    limit: int = Query(
        default=10,
        ge=1,
        le=50,
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_recent_activity(
        db=db,
        limit=limit,
    )
