from fastapi import (
    APIRouter,
    Depends,
    Query,
    status
)
from fastapi import Path
from app.schemas import CustomerActivitySummaryResponse
from app.schemas import CustomerBillingHistoryResponse

from app.services import customer_history_service
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import require_admin

from app.schemas import (
    CustomerCreate,
    CustomerUpdate,
    CustomerResponse
)

from app.services import customer_service


router = APIRouter(
    prefix="/customers",
    tags=["Customers"]
)


# CREATE CUSTOMER
@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer"
)
def create_customer(
    data: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    return customer_service.create_customer(
        db=db,
        data=data,
        performed_by=current_user.email
    )


# LIST CUSTOMERS
@router.get(
    "",
    response_model=list[CustomerResponse],
    summary="Retrieve all customers"
)
def list_customers(
    search: str | None = Query(
        default=None,
        max_length=150
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    return customer_service.list_customers(
        db=db,
        search=search
    )


# GET CUSTOMER
@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
    summary="Retrieve customer by ID"
)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    return customer_service.get_customer(
        db=db,
        customer_id=customer_id
    )


# UPDATE CUSTOMER
@router.put(
    "/{customer_id}",
    response_model=CustomerResponse,
    summary="Update customer information"
)
def update_customer(
    customer_id: int,
    data: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    return customer_service.update_customer(
        db=db,
        customer_id=customer_id,
        data=data,
        performed_by=current_user.email
    )

# ============================================================
# CUSTOMER BILLING HISTORY
# ============================================================

@router.get(
    "/{customer_id}/billing-history",
    response_model=CustomerBillingHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get customer billing history",
    description=(
        "Returns the complete chronological billing timeline "
        "for a customer, including subscription activities, "
        "plan changes, invoices, payments and refunds. "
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
            "description": "Customer not found"
        },
        422: {
            "description": "Invalid customer ID"
        }
    }
)
def get_customer_billing_history(
    customer_id: int = Path(
        ...,
        gt=0,
        description="Unique customer identifier"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    return customer_history_service.get_customer_billing_history(
        db=db,
        customer_id=customer_id
    )

# ============================================================
# CUSTOMER ACTIVITY SUMMARY API
# ============================================================

@router.get(
    "/{customer_id}/activity-summary",
    response_model=CustomerActivitySummaryResponse,
    status_code=200,
    summary="Get customer activity summary",
    description=(
        "Returns consolidated customer subscription, "
        "invoice, payment and refund statistics, "
        "including gross payments, net payments "
        "and outstanding invoice amounts. "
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
            "description": "Customer not found"
        },
        422: {
            "description": "Invalid customer ID"
        }
    }
)
def get_customer_activity_summary(
    customer_id: int = Path(
        ...,
        gt=0,
        description="Unique customer identifier"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):

    return customer_history_service.get_customer_activity_summary(
        db=db,
        customer_id=customer_id
    )
