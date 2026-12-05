from fastapi import (
    APIRouter,
    Depends,
    Query,
    Response,
    status
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user

from app.schemas import (
    PlanCreate,
    PlanUpdate,
    PlanResponse
)

from app.services import plan_service


router = APIRouter(
    prefix="/plans",
    tags=["Plans"]
)


# CREATE PLAN
@router.post(
    "",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a subscription plan"
)
def create_plan(
    data: PlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return plan_service.create_plan(
        db=db,
        data=data,
        performed_by=current_user.email
    )


# LIST PLANS
@router.get(
    "",
    response_model=list[PlanResponse],
    summary="Retrieve subscription plans"
)
def list_plans(
    include_archived: bool = False,
    search: str | None = Query(
        default=None,
        max_length=100
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return plan_service.list_plans(
        db=db,
        include_archived=include_archived,
        search=search
    )


# UPDATE PLAN
@router.put(
    "/{plan_id}",
    response_model=PlanResponse,
    summary="Update a subscription plan"
)
def update_plan(
    plan_id: int,
    data: PlanUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return plan_service.update_plan(
        db=db,
        plan_id=plan_id,
        data=data,
        performed_by=current_user.email
    )


# ARCHIVE PLAN
@router.patch(
    "/{plan_id}/archive",
    response_model=PlanResponse,
    summary="Archive a subscription plan"
)
def archive_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return plan_service.archive_plan(
        db=db,
        plan_id=plan_id,
        performed_by=current_user.email
    )


# DELETE PLAN
@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an unused subscription plan"
)
def delete_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    plan_service.delete_plan(
        db=db,
        plan_id=plan_id,
        performed_by=current_user.email
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )