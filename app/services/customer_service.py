from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Customer, AuditLog
from app.schemas import CustomerCreate, CustomerUpdate


# CUSTOMER SNAPSHOT
def customer_snapshot(customer: Customer) -> dict:
    return {
        "name": customer.name,
        "email": customer.email,
        "company_name": customer.company_name
    }


# CREATE CUSTOMER
def create_customer(
    db: Session,
    data: CustomerCreate,
    performed_by: str
) -> Customer:

    email = str(data.email).lower()

    existing_customer = db.scalar(
        select(Customer).where(
            Customer.email == email
        )
    )

    if existing_customer is not None:
        raise HTTPException(
            status_code=409,
            detail="Customer email already exists"
        )

    customer = Customer(
        name=data.name,
        email=email,
        company_name=data.company_name
    )

    try:
        db.add(customer)

        # Generate customer ID before creating audit log
        db.flush()

        audit_log = AuditLog(
            entity_type="customer",
            entity_id=customer.id,
            action="created",
            old_value=None,
            new_value=customer_snapshot(customer),
            performed_by=performed_by
        )

        db.add(audit_log)

        # Save customer and audit log together
        db.commit()
        db.refresh(customer)

        return customer

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Customer email already exists"
        )

    except Exception:
        db.rollback()
        raise


# GET CUSTOMER
def get_customer(
    db: Session,
    customer_id: int
) -> Customer:

    customer = db.get(Customer, customer_id)

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    return customer


# LIST CUSTOMERS
def list_customers(
    db: Session,
    search: str | None = None
) -> list[Customer]:

    query = select(Customer)

    if search:
        query = query.where(
            or_(
                Customer.name.icontains(
                    search,
                    autoescape=True
                ),
                Customer.email.icontains(
                    search,
                    autoescape=True
                ),
                Customer.company_name.icontains(
                    search,
                    autoescape=True
                )
            )
        )

    query = query.order_by(Customer.id)

    return list(db.scalars(query).all())


# UPDATE CUSTOMER
def update_customer(
    db: Session,
    customer_id: int,
    data: CustomerUpdate,
    performed_by: str
) -> Customer:

    customer = db.scalar(
        select(Customer)
        .where(Customer.id == customer_id)
        .with_for_update()
    )

    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer not found"
        )

    email = str(data.email).lower()

    existing_customer = db.scalar(
        select(Customer).where(
            Customer.email == email,
            Customer.id != customer_id
        )
    )

    if existing_customer is not None:
        raise HTTPException(
            status_code=409,
            detail="Customer email already exists"
        )

    # Capture previous customer details
    old_value = customer_snapshot(customer)

    customer.name = data.name
    customer.email = email
    customer.company_name = data.company_name

    # Capture updated customer details
    new_value = customer_snapshot(customer)

    try:

        # Record audit log only when details change
        if old_value != new_value:

            audit_log = AuditLog(
                entity_type="customer",
                entity_id=customer.id,
                action="updated",
                old_value=old_value,
                new_value=new_value,
                performed_by=performed_by
            )

            db.add(audit_log)

        # Save changes and audit log together
        db.commit()
        db.refresh(customer)

        return customer

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Customer email already exists"
        )

    except Exception:
        db.rollback()
        raise