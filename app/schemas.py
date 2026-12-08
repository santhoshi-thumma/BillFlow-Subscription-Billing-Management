from datetime import datetime

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict
)
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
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
    role: str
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
    FAILED = "failed"
class InvoiceMonitoringStatus(str, Enum):
    DRAFT = "draft"
    UNPAID = "unpaid"
    PAID = "paid"
    VOID = "void"
    FAILED = "failed"
    REFUNDED = "refunded"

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

    # Financial invoice status
    status: InvoiceStatus

    # Administrative monitoring status
    monitoring_status: InvoiceMonitoringStatus | None = None

    # Timestamp information
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    AliasChoices,
    model_validator,
)


class ProrationAdjustmentType(str, Enum):
    UPGRADE = "upgrade"
    DOWNGRADE = "downgrade"
    LATERAL = "lateral"


class ProrationPreviewRequest(BaseModel):


    model_config = ConfigDict(extra="forbid")

    new_plan_id: int = Field(
        gt=0,
        description="ID of the selected new plan",
    )


class ProrationPlanChangeRequest(BaseModel):


    model_config = ConfigDict(extra="forbid")

    new_plan_id: int = Field(
        gt=0,
        validation_alias=AliasChoices(
            "new_plan_id",
            "plan_id",
        ),
        description="ID of the selected new plan",
    )

    request_id: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Unique request identifier",
    )
    expected_old_plan_id: int | None = Field(
        default=None,
        gt=0,
    )

    expected_net_amount: Decimal | None = Field(
        default=None,
        max_digits=12,
        decimal_places=2,
    )

    expected_effective_date: date | None = None

    @model_validator(mode="after")
    def validate_preview_confirmation(self):

        values = (
            self.expected_old_plan_id,
            self.expected_net_amount,
            self.expected_effective_date,
        )

        if any(value is not None for value in values):
            if any(value is None for value in values):
                raise ValueError(
                    "All preview confirmation fields "
                    "must be provided together"
                )

        return self


class ProrationPreviewResponse(BaseModel):
    """
    Financial preview displayed before confirming
    a subscription upgrade or downgrade.
    """

    subscription_id: int
    billing_cycle_id: int
    invoice_id: int

    old_plan_id: int
    old_plan_name: str
    old_plan_price: Decimal

    new_plan_id: int
    new_plan_name: str
    new_plan_price: Decimal

    billing_interval: Literal["monthly", "yearly"]

    cycle_start_date: date
    cycle_end_date: date
    renewal_date: date
    effective_date: date

    total_days: int = Field(gt=0)
    remaining_days: int = Field(ge=0)

    credit_amount: Decimal = Field(ge=0)
    charge_amount: Decimal = Field(ge=0)
    net_amount: Decimal

    amount_due: Decimal = Field(ge=0)
    customer_credit: Decimal = Field(ge=0)

    adjustment_type: ProrationAdjustmentType

    currency: Literal["INR"] = "INR"

    @model_validator(mode="after")
    def validate_financial_details(self):

        if self.remaining_days > self.total_days:
            raise ValueError(
                "Remaining days cannot exceed total days"
            )

        expected_net = (
            self.charge_amount - self.credit_amount
        )

        if self.net_amount != expected_net:
            raise ValueError(
                "Invalid net adjustment amount"
            )

        if self.amount_due != max(
            self.net_amount,
            Decimal("0.00"),
        ):
            raise ValueError(
                "Invalid amount due"
            )

        if self.customer_credit != max(
            -self.net_amount,
            Decimal("0.00"),
        ):
            raise ValueError(
                "Invalid customer credit"
            )

        return self


class ProrationAdjustmentResponse(BaseModel):
    """
    Response representing a stored proration adjustment.
    """

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int

    subscription_id: int
    billing_cycle_id: int
    invoice_id: int

    old_plan_id: int
    new_plan_id: int

    old_plan_name: str
    new_plan_name: str

    old_plan_price: Decimal
    new_plan_price: Decimal

    total_days: int
    remaining_days: int

    credit_amount: Decimal
    charge_amount: Decimal
    net_amount: Decimal

    adjustment_type: ProrationAdjustmentType

    request_id: str
    effective_date: date

    performed_by: str
    created_at: datetime

class SubscriptionBillingDetails(BaseModel):

    billing_cycle_id: int
    cycle_start_date: date
    cycle_end_date: date
    renewal_date: date
    total_days: int
    remaining_days: int
    status: str


class SubscriptionDetailsResponse(SubscriptionResponse):

    customer_name: str
    customer_email: str
    company_name: str | None = None

    plan_name: str
    plan_price: Decimal
    billing_interval: Literal["monthly", "yearly"]
    plan_archived: bool

    billing_cycle: SubscriptionBillingDetails | None = None
# ============================================================
# MILESTONE 2 - TASK 3
# PAYMENT AND WEBHOOK SCHEMAS
# ============================================================


class PaymentStatus(str, Enum):

    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"


class PaymentMethod(str, Enum):

    MOCK_CARD = "mock_card"
    MOCK_UPI = "mock_upi"
    MOCK_NET_BANKING = "mock_net_banking"


class WebhookEventType(str, Enum):

    PAYMENT_SUCCESS = "payment_success"
    PAYMENT_FAILED = "payment_failed"
    PAYMENT_REFUNDED = "payment_refunded"


class WebhookProcessingStatus(str, Enum):

    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


# ============================================================
# PAYMENT PROCESSING REQUEST
# ============================================================

class PaymentProcessRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    invoice_id: int = Field(
        gt=0,
        description="Invoice to be paid",
    )

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
        description="Payment amount in INR",
    )

    payment_method: PaymentMethod = (
        PaymentMethod.MOCK_CARD
    )

    request_id: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Unique payment request identifier",
    )


# ============================================================
# PAYMENT RESPONSE
# ============================================================

class PaymentResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int

    invoice_id: int

    payment_reference: str

    request_id: str | None = None

    gateway_transaction_id: str | None = None

    amount: Decimal

    payment_method: str

    status: PaymentStatus

    failure_reason: str | None = None

    payment_date: datetime | None = None

    refunded_at: datetime | None = None

    created_at: datetime

    updated_at: datetime


# ============================================================
# PAYMENT PROCESSING RESPONSE
# ============================================================

class PaymentProcessResponse(BaseModel):

    message: str

    payment: PaymentResponse

    invoice_status: InvoiceStatus

    subscription_status: Literal[
        "trial",
        "active",
        "past_due",
        "paused",
        "cancelled",
    ]

    webhook_event_id: str | None = None

    duplicate_request: bool = False

    currency: Literal["INR"] = "INR"


# ============================================================
# PAYMENT DETAILS RESPONSE
# ============================================================

class PaymentDetailsResponse(PaymentResponse):

    invoice_number: str

    customer_id: int

    customer_name: str

    customer_email: str

    subscription_id: int

    plan_name: str

    invoice_total: Decimal

    invoice_status: InvoiceStatus

    currency: Literal["INR"] = "INR"


# ============================================================
# PAYMENT REFUND REQUEST
# ============================================================

class PaymentRefundRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(
        min_length=3,
        max_length=255,
        description="Reason for requesting a refund",
    )

    request_id: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )


# ============================================================
# WEBHOOK EVENT REQUEST
# ============================================================

class WebhookEventRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(
        min_length=8,
        max_length=100,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    event_type: WebhookEventType

    payment_reference: str = Field(
        min_length=1,
        max_length=100,
    )

    gateway_transaction_id: str = Field(
        min_length=1,
        max_length=100,
    )

    invoice_id: int = Field(gt=0)

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    currency: Literal["INR"] = "INR"

    failure_reason: str | None = Field(
        default=None,
        max_length=255,
    )

    event_timestamp: datetime


# ============================================================
# WEBHOOK EVENT RESPONSE
# ============================================================

class WebhookEventResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int

    event_id: str

    payment_id: int

    event_type: WebhookEventType

    payload: dict

    status: WebhookProcessingStatus

    error_message: str | None = None

    received_at: datetime

    processed_at: datetime | None = None


# ============================================================
# WEBHOOK PROCESSING RESPONSE
# ============================================================

class WebhookProcessingResponse(BaseModel):

    message: str

    event_id: str

    status: WebhookProcessingStatus

    duplicate_event: bool = False


# ============================================================
# PAYMENT DASHBOARD SUMMARY
# ============================================================

class PaymentSummaryResponse(BaseModel):

    total_payments: int = Field(ge=0)

    successful_payments: int = Field(ge=0)

    failed_payments: int = Field(ge=0)

    pending_payments: int = Field(ge=0)

    refunded_payments: int = Field(ge=0)

    total_collected: Decimal = Field(ge=0)

    total_refunded: Decimal = Field(ge=0)

    net_collected: Decimal

    success_rate: Decimal = Field(
        ge=0,
        le=100,
    )

    currency: Literal["INR"] = "INR"
# ============================================================
# PAYMENT REFUND RESPONSE
# ============================================================

class PaymentRefundResponse(BaseModel):

    message: str

    payment: PaymentDetailsResponse

    refund_reference: str

    refund_request_id: str

    refund_amount: Decimal

    refund_reason: str

    refunded_at: datetime

    invoice_status: InvoiceStatus

    subscription_status: Literal[
        "trial",
        "active",
        "past_due",
        "paused",
        "cancelled",
    ]

    webhook_event_id: str

    duplicate_request: bool = False

    currency: Literal["INR"] = "INR"
# ============================================================
# MILESTONE 3 - DASHBOARD SCHEMAS
# ============================================================

class DashboardSummaryResponse(BaseModel):
    total_customers: int
    total_subscriptions: int
    active_subscriptions: int
    cancelled_subscriptions: int
    total_plans: int
    mrr: Decimal
    arr: Decimal
    churn_rate: Decimal
    trial_conversion_rate: Decimal | None = None
    total_trials: int
    converted_trials: int
    total_collected: Decimal
    total_refunded: Decimal
    net_collected: Decimal
    outstanding_amount: Decimal
    currency: str = "INR"


class RevenueByPlanResponse(BaseModel):
    plan_id: int
    plan: str
    billing_interval: str
    active_subscriptions: int
    revenue: Decimal
    currency: str = "INR"


class SubscriptionMetricsResponse(BaseModel):
    total: int
    active: int
    trial: int
    past_due: int
    paused: int
    cancelled: int
    churn_rate: Decimal
    trial_conversion_rate: Decimal | None = None
    total_trials: int
    converted_trials: int


class DashboardActivityResponse(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    action: str
    performed_by: str
    created_at: datetime
# ============================================================
# MILESTONE 3 - FAILED PAYMENT MONITORING
# ============================================================

class FailedPaymentResponse(PaymentDetailsResponse):

    total_attempts: int = Field(ge=1)

    retry_attempt_count: int = Field(ge=0)

    max_retry_attempts: int = Field(default=3, ge=0)

    next_retry_date: datetime | None = None

    retry_eligible: bool

    retry_status: Literal[
        "waiting",
        "ready",
        "exhausted"
    ]
# ============================================================
# MILESTONE 3 - REFUND HISTORY
# ============================================================

class RefundHistoryResponse(BaseModel):

    id: int

    payment_id: int

    invoice_id: int

    invoice_number: str

    customer_id: int

    customer_name: str

    customer_email: EmailStr

    subscription_id: int

    plan_name: str

    payment_reference: str

    refund_reference: str

    request_id: str

    webhook_event_id: str

    amount: Decimal

    reason: str

    performed_by: str

    refunded_at: datetime

    created_at: datetime

    currency: Literal["INR"] = "INR"

    model_config = ConfigDict(
        from_attributes=True
    )

# ==========================================================
# MILESTONE 3 - TASK 3: CUSTOMER BILLING TIMELINE SCHEMAS
# ==========================================================

from datetime import datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field


class BillingTimelineEvent(BaseModel):

    event_id: str

    event_type: str

    title: str

    description: str

    entity_type: Literal[
        "subscription",
        "invoice",
        "payment",
        "refund"
    ]

    entity_id: int

    customer_id: int

    subscription_id: int | None = None

    invoice_id: int | None = None

    payment_id: int | None = None

    refund_id: int | None = None

    amount: Decimal | None = None

    currency: Literal["INR"] = "INR"

    old_status: str | None = None

    new_status: str | None = None

    old_plan_name: str | None = None

    new_plan_name: str | None = None

    reference: str | None = None

    performed_by: str | None = None

    occurred_at: datetime

    source: Literal["audit_log", "billing_record"]

    audit_log_id: int | None = None


class CustomerBillingHistoryResponse(BaseModel):

    customer_id: int

    customer_name: str

    customer_email: str

    company_name: str | None = None

    total_events: int = Field(ge=0)

    total_subscriptions: int = Field(ge=0)

    total_invoices: int = Field(ge=0)

    total_payments: int = Field(ge=0)

    total_refunds: int = Field(ge=0)

    currency: Literal["INR"] = "INR"

    events: list[BillingTimelineEvent] = Field(
        default_factory=list
    )

# ============================================================
# SUBSCRIPTION CHANGE HISTORY SCHEMAS
# ============================================================

class SubscriptionPlanChangeResponse(BaseModel):

    audit_log_id: int

    subscription_id: int

    old_plan_id: int | None = None
    new_plan_id: int | None = None

    old_plan_name: str | None = None
    new_plan_name: str | None = None

    old_plan_price: Decimal | None = None
    new_plan_price: Decimal | None = None

    adjustment_type: str | None = None

    charge_amount: Decimal | None = None
    credit_amount: Decimal | None = None
    net_amount: Decimal | None = None

    amount_due: Decimal | None = None
    customer_credit: Decimal | None = None

    currency: Literal["INR"] = "INR"

    performed_by: str | None = None

    occurred_at: datetime


class SubscriptionHistoryResponse(BaseModel):

    subscription_id: int

    customer_id: int
    customer_name: str

    current_plan_id: int
    current_plan_name: str

    current_status: str

    total_plan_changes: int = Field(ge=0)

    total_events: int = Field(ge=0)

    currency: Literal["INR"] = "INR"

    plan_changes: list[SubscriptionPlanChangeResponse] = Field(
        default_factory=list
    )

    events: list[BillingTimelineEvent] = Field(
        default_factory=list
    )

# ============================================================
# CUSTOMER ACTIVITY SUMMARY SCHEMA
# ============================================================

class CustomerActivitySummaryResponse(BaseModel):

    # Customer information

    customer_id: int
    customer_name: str
    customer_email: str
    company_name: str | None = None

    # Subscription statistics

    total_subscriptions: int = Field(ge=0)
    active_subscriptions: int = Field(ge=0)
    trial_subscriptions: int = Field(ge=0)
    past_due_subscriptions: int = Field(ge=0)
    paused_subscriptions: int = Field(ge=0)
    cancelled_subscriptions: int = Field(ge=0)

    # Invoice statistics

    total_invoices: int = Field(ge=0)
    paid_invoices: int = Field(ge=0)
    unpaid_invoices: int = Field(ge=0)
    failed_invoices: int = Field(ge=0)
    draft_invoices: int = Field(ge=0)
    void_invoices: int = Field(ge=0)

    # Payment statistics

    total_payments: int = Field(ge=0)
    successful_payments: int = Field(ge=0)
    failed_payments: int = Field(ge=0)
    pending_payments: int = Field(ge=0)
    refunded_payments: int = Field(ge=0)

    # Refund statistics

    refunds: int = Field(ge=0)

    # Financial summary

    total_billed: Decimal = Field(ge=0)
    total_paid: Decimal = Field(ge=0)
    total_refunded: Decimal = Field(ge=0)
    net_paid: Decimal = Field(ge=0)
    total_outstanding: Decimal = Field(ge=0)

    currency: Literal["INR"] = "INR"
