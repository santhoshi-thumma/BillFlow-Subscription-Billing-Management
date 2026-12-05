from datetime import datetime

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict
)


class UserCreate(BaseModel):
    full_name: str = Field(
        min_length=2,
        max_length=150
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )

    model_config = ConfigDict(
        str_strip_whitespace=False
    )


class UserLogin(BaseModel):
    email: EmailStr

    password: str = Field(
        min_length=1,
        max_length=128
    )


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    message: str
# Subscription schemas

from datetime import date
from app.services.subscription_service import (
    SubscriptionStatus
)


class SubscriptionStatusUpdate(BaseModel):
    status: SubscriptionStatus


class SubscriptionResponse(BaseModel):
    id: int
    customer_id: int
    plan_id: int

    status: SubscriptionStatus

    start_date: date
    end_date: date | None
    trial_end_date: date | None

    status_changed_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )
# ==========================================
# TASK 5: PLAN MANAGEMENT SCHEMAS
# ==========================================

from decimal import Decimal
from typing import Literal


class PlanCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=100
    )

    price: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    billing_interval: Literal["monthly", "yearly"]

    trial_days: int = Field(
        default=0,
        ge=0,
        le=365
    )

    features: list[str] = Field(
        default_factory=list
    )

    model_config = ConfigDict(
        str_strip_whitespace=True
    )


class PlanUpdate(PlanCreate):
    pass


class PlanResponse(PlanCreate):
    id: int
    archived: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )

class CustomerCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=150
    )

    email: EmailStr = Field(
        max_length=255
    )

    company_name: str | None = Field(
        default=None,
        max_length=150
    )

    model_config = ConfigDict(
        str_strip_whitespace=True
    )


class CustomerUpdate(CustomerCreate):
    pass


class CustomerResponse(CustomerCreate):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )

class SubscriptionCreate(BaseModel):
    customer_id: int = Field(gt=0)
    plan_id: int = Field(gt=0)


class SubscriptionPlanChange(BaseModel):
    plan_id: int = Field(gt=0)
# Task 9 - Billing Cycle Schemas

class BillingCycleCreate(BaseModel):
    subscription_id: int = Field(gt=0)


class BillingCycleResponse(BaseModel):
    id: int
    subscription_id: int
    cycle_start_date: date
    cycle_end_date: date
    renewal_date: date
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )
# AUDIT LOG RESPONSE
class AuditLogResponse(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    action: str
    old_value: dict | None
    new_value: dict | None
    performed_by: str
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )
# ==========================================
# MILESTONE 2 - TASK 1: INVOICE SCHEMAS
# ==========================================

from enum import Enum


# Valid invoice statuses
class InvoiceStatus(str, Enum):
    DRAFT = "draft"
    UNPAID = "unpaid"
    PAID = "paid"
    VOID = "void"


# Invoice generation request
class InvoiceGenerate(BaseModel):
    subscription_id: int = Field(
        gt=0,
        description="Active subscription ID"
    )

    tax_rate: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2,
        description="Applicable tax percentage"
    )

    model_config = ConfigDict(
        extra="forbid"
    )


# Complete invoice response
class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str

    subscription_id: int
    customer_id: int
    billing_cycle_id: int

    # Customer information
    customer_name: str
    customer_email: EmailStr
    company_name: str | None

    # Plan information
    plan_name: str
    billing_interval: Literal["monthly", "yearly"]

    # Invoice dates
    invoice_date: date
    due_date: date

    # Financial information
    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    total_amount: Decimal

    # Invoice status
    status: InvoiceStatus

    # Timestamp information
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )