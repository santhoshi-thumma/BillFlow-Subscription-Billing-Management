from fastapi import (
    APIRouter,
    Depends,
    Query,
    status
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user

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
    current_user: User = Depends(get_current_user)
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
    current_user: User = Depends(get_current_user)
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
    current_user: User = Depends(get_current_user)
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
    current_user: User = Depends(get_current_user)
):
    return customer_service.update_customer(
        db=db,
        customer_id=customer_id,
        data=data,
        performed_by=current_user.email
    )