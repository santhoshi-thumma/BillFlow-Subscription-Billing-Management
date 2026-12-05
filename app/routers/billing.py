from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user

from app.schemas import (
    BillingCycleCreate,
    BillingCycleResponse
)

from app.services.billing_service import (
    generate_billing_cycle,
    get_billing_cycles
)


router = APIRouter(
    prefix="/billing-cycles",
    tags=["Billing Cycles"]
)


@router.post(
    "/generate",
    response_model=BillingCycleResponse,
    summary="Generate subscription billing cycle"
)
def create_billing_cycle(
    data: BillingCycleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return generate_billing_cycle(
        db=db,
        subscription_id=data.subscription_id
    )


@router.get(
    "/{subscription_id}",
    response_model=list[BillingCycleResponse],
    summary="View subscription billing history"
)
def billing_history(
    subscription_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_billing_cycles(
        db=db,
        subscription_id=subscription_id
    )