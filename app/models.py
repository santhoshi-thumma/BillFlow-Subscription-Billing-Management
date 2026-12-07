
from sqlalchemy import (
    Column, Integer, String, Numeric, Date,
    DateTime, ForeignKey, Boolean, JSON,
    CheckConstraint, Text, func, UniqueConstraint
)
from sqlalchemy import JSON, func
from sqlalchemy.orm import relationship
from app.database import Base
from sqlalchemy import Index, text

# Common timestamp fields
class TimestampMixin:
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )


# 1. Plans Table
class Plan(TimestampMixin, Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True)

    name = Column(String(100), nullable=False)
    price = Column(Numeric(12, 2), nullable=False)
    billing_interval = Column(String(20), nullable=False)
    trial_days = Column(Integer, default=0, nullable=False)
    features = Column(JSON, default=list, nullable=False)
    archived = Column(Boolean, default=False, nullable=False)

    subscriptions = relationship(
        "Subscription",
        back_populates="plan"
    )

    __table_args__ = (
        CheckConstraint("price >= 0"),
        CheckConstraint("trial_days >= 0"),
        CheckConstraint(
            "billing_interval IN ('monthly', 'yearly')"
        ),
    )


# 2. Customers Table
class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)

    name = Column(String(150), nullable=False)

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    company_name = Column(String(150))

    subscriptions = relationship(
        "Subscription",
        back_populates="customer"
    )

    invoices = relationship(
        "Invoice",
        back_populates="customer"
    )


# 3. Subscriptions Table
class Subscription(TimestampMixin, Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True)

    customer_id = Column(
        Integer,
        ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    plan_id = Column(
        Integer,
        ForeignKey("plans.id"),
        nullable=False,
        index=True
    )

    status = Column(String(20), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date)
    trial_end_date = Column(Date)

    status_changed_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    customer = relationship(
        "Customer",
        back_populates="subscriptions"
    )

    plan = relationship(
        "Plan",
        back_populates="subscriptions"
    )

    billing_cycles = relationship(
        "BillingCycle",
        back_populates="subscription"
    )

    invoices = relationship(
        "Invoice",
        back_populates="subscription"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('trial', 'active', 'past_due', "
            "'paused', 'cancelled')",
            name="subscriptions_status_check"
        ),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date"
        ),
    )


# 4. Billing Cycles Table
class BillingCycle(TimestampMixin, Base):
    __tablename__ = "billing_cycles"

    id = Column(Integer, primary_key=True)

    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id"),
        nullable=False,
        index=True
    )

    cycle_start_date = Column(Date, nullable=False)
    cycle_end_date = Column(Date, nullable=False)
    renewal_date = Column(Date, nullable=False)

    status = Column(
        String(20),
        default="pending",
        nullable=False
    )

    subscription = relationship(
        "Subscription",
        back_populates="billing_cycles"
    )

    # One regular invoice per billing cycle
    invoice = relationship(
        "Invoice",
        back_populates="billing_cycle",
        uselist=False
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'completed')"
        ),
        CheckConstraint(
            "cycle_end_date >= cycle_start_date"
        ),
        UniqueConstraint(
            "subscription_id",
            "cycle_start_date",
            name="uq_billing_cycle_subscription_start"
        ),
    )



class Invoice(TimestampMixin, Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True)

    invoice_number = Column(
        String(50),
        unique=True,
        nullable=False
    )

    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id"),
        nullable=False,
        index=True
    )

    customer_id = Column(
        Integer,
        ForeignKey("customers.id"),
        nullable=False,
        index=True
    )

    # Billing cycle reference
    billing_cycle_id = Column(
        Integer,
        ForeignKey(
            "billing_cycles.id",
            name="fk_invoice_billing_cycle"
        ),
        nullable=False
    )

    # Historical customer information
    customer_name = Column(
        String(150),
        nullable=False
    )

    customer_email = Column(
        String(255),
        nullable=False
    )

    company_name = Column(
        String(150),
        nullable=True
    )

    # Historical plan information
    plan_name = Column(
        String(100),
        nullable=False
    )

    billing_interval = Column(
        String(20),
        nullable=False
    )

    # Invoice dates
    invoice_date = Column(
        Date,
        nullable=False
    )

    due_date = Column(
        Date,
        nullable=False
    )

    # Financial information
    subtotal = Column(
        Numeric(12, 2),
        nullable=False
    )

    tax_rate = Column(
        Numeric(5, 2),
        default=0,
        server_default="0.00",
        nullable=False
    )

    tax_amount = Column(
        Numeric(12, 2),
        default=0,
        nullable=False
    )

    total_amount = Column(
        Numeric(12, 2),
        nullable=False
    )

    # Invoice payment status
    status = Column(
        String(20),
        default="draft",
        nullable=False
    )

    # Relationships
    subscription = relationship(
        "Subscription",
        back_populates="invoices"
    )

    customer = relationship(
        "Customer",
        back_populates="invoices"
    )

    billing_cycle = relationship(
        "BillingCycle",
        back_populates="invoice"
    )

    payments = relationship(
        "Payment",
        back_populates="invoice"
    )

    # Database integrity constraints
    __table_args__ = (
        CheckConstraint(
    "status IN "
    "('draft', 'paid', 'unpaid', 'void', 'failed')",
    name="chk_invoice_payment_status"
),
        CheckConstraint(
            "subtotal >= 0"
        ),

        CheckConstraint(
            "tax_amount >= 0"
        ),

        CheckConstraint(
            "total_amount = subtotal + tax_amount"
        ),

        CheckConstraint(
            "due_date >= invoice_date"
        ),

        UniqueConstraint(
            "billing_cycle_id",
            name="uq_invoice_billing_cycle"
        ),

        CheckConstraint(
            "billing_interval IN ('monthly', 'yearly')",
            name="chk_invoice_billing_interval"
        ),

        CheckConstraint(
            "tax_rate BETWEEN 0 AND 100",
            name="chk_invoice_tax_rate"
        ),
    )


# 6. Payments Table
class Payment(TimestampMixin, Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True)

    invoice_id = Column(
        Integer,
        ForeignKey("invoices.id"),
        nullable=False,
        index=True
    )

    payment_reference = Column(
        String(100),
        unique=True,
        nullable=False
    )

    # Idempotency protection
    request_id = Column(
        String(64),
        unique=True,
        nullable=True
    )

    # Mock gateway transaction reference
    gateway_transaction_id = Column(
        String(100),
        unique=True,
        nullable=True
    )

    amount = Column(
        Numeric(12, 2),
        nullable=False
    )

    payment_method = Column(
        String(50),
        nullable=False
    )

    status = Column(
        String(20),
        default="pending",
        nullable=False
    )

    failure_reason = Column(
        String(255),
        nullable=True
    )

    payment_date = Column(
        DateTime(timezone=True),
        nullable=True
    )

    refunded_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    invoice = relationship(
        "Invoice",
        back_populates="payments"
    )

    webhook_events = relationship(
        "WebhookEvent",
        back_populates="payment"
    )

    # Database integrity constraints
    __table_args__ = (
    CheckConstraint(
        "amount > 0"
    ),

    CheckConstraint(
        "status IN "
        "('pending', 'success', 'failed', 'refunded')"
    ),

    Index(
        "uq_payment_success_per_invoice",
        "invoice_id",
        unique=True,
        postgresql_where=text(
            "status = 'success'"
        ),
        sqlite_where=text(
            "status = 'success'"
        ),
    ),
)


# 7. Audit Logs Table
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)

    entity_type = Column(
        String(50),
        nullable=False
    )

    entity_id = Column(
        Integer,
        nullable=False,
        index=True
    )

    action = Column(
        String(50),
        nullable=False
    )

    old_value = Column(JSON)
    new_value = Column(JSON)

    performed_by = Column(
        String(255),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


# 8. Users Table
class User(TimestampMixin, Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)

    full_name = Column(
        String(150),
        nullable=False
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    hashed_password = Column(
        String(255),
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    role = Column(
        String(20),
        default="user",
        server_default="user",
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'user')",
            name="ck_users_role"
        ),
    )


class ProrationAdjustment(Base):
    """
    Stores financial adjustments generated when a customer
    upgrades or downgrades an existing subscription plan.

    Original invoices remain unchanged for financial integrity
    and historical auditing.
    """

    __tablename__ = "proration_adjustments"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id"),
        nullable=False,
    )

    billing_cycle_id = Column(
        Integer,
        ForeignKey("billing_cycles.id"),
        nullable=False,
    )

    invoice_id = Column(
        Integer,
        ForeignKey("invoices.id"),
        nullable=False,
    )

    old_plan_id = Column(
        Integer,
        ForeignKey("plans.id"),
        nullable=False,
    )

    new_plan_id = Column(
        Integer,
        ForeignKey("plans.id"),
        nullable=False,
    )

    old_plan_name = Column(
        String(100),
        nullable=False,
    )

    new_plan_name = Column(
        String(100),
        nullable=False,
    )

    old_plan_price = Column(
        Numeric(12, 2),
        nullable=False,
    )

    new_plan_price = Column(
        Numeric(12, 2),
        nullable=False,
    )

    total_days = Column(
        Integer,
        nullable=False,
    )

    remaining_days = Column(
        Integer,
        nullable=False,
    )

    credit_amount = Column(
        Numeric(12, 2),
        nullable=False,
    )

    charge_amount = Column(
        Numeric(12, 2),
        nullable=False,
    )

    net_amount = Column(
        Numeric(12, 2),
        nullable=False,
    )

    adjustment_type = Column(
        String(20),
        nullable=False,
    )

    request_id = Column(
        String(64),
        nullable=False,
    )

    effective_date = Column(
        Date,
        nullable=False,
    )

    performed_by = Column(
        String(255),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "request_id",
            name="uq_proration_request_id",
        ),

        CheckConstraint(
            "old_plan_id <> new_plan_id",
            name="ck_proration_different_plans",
        ),

        CheckConstraint(
            "old_plan_price >= 0",
            name="ck_proration_old_price",
        ),

        CheckConstraint(
            "new_plan_price >= 0",
            name="ck_proration_new_price",
        ),

        CheckConstraint(
            "total_days > 0",
            name="ck_proration_total_days",
        ),

        CheckConstraint(
            "remaining_days >= 0 "
            "AND remaining_days <= total_days",
            name="ck_proration_remaining_days",
        ),

        CheckConstraint(
            "credit_amount >= 0",
            name="ck_proration_credit",
        ),

        CheckConstraint(
            "charge_amount >= 0",
            name="ck_proration_charge",
        ),

        CheckConstraint(
            "net_amount = charge_amount - credit_amount",
            name="ck_proration_net_amount",
        ),

        CheckConstraint(
            "adjustment_type IN "
            "('upgrade', 'downgrade', 'lateral')",
            name="ck_proration_adjustment_type",
        ),

        Index(
            "ix_proration_subscription_date",
            "subscription_id",
            "effective_date",
        ),

        Index(
            "ix_proration_billing_cycle",
            "billing_cycle_id",
        ),

        Index(
            "ix_proration_invoice",
            "invoice_id",
        ),
    )
# ============================================================
# WEBHOOK EVENT MODEL
# ============================================================

class WebhookEvent(Base):
    """
    Stores mock payment gateway events and their
    processing history.

    Unique event identifiers prevent the same webhook
    from being processed multiple times.
    """

    __tablename__ = "webhook_events"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    event_id = Column(
        String(100),
        unique=True,
        nullable=False
    )

    payment_id = Column(
        Integer,
        ForeignKey("payments.id"),
        nullable=False,
        index=True
    )

    event_type = Column(
        String(30),
        nullable=False
    )

    payload = Column(
        JSON,
        nullable=False
    )

    status = Column(
        String(20),
        default="pending",
        server_default="pending",
        nullable=False
    )

    error_message = Column(
        String(500),
        nullable=True
    )

    received_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    processed_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    payment = relationship(
        "Payment",
        back_populates="webhook_events"
    )

    # Database integrity constraints
    __table_args__ = (
        CheckConstraint(
            "event_type IN "
            "('payment_success', "
            "'payment_failed', "
            "'payment_refunded')",
            name="chk_webhook_event_type"
        ),

        CheckConstraint(
            "status IN "
            "('pending', 'processed', 'failed')",
            name="chk_webhook_processing_status"
        ),
    )

# ============================================================
# REFUND MODEL
# ============================================================

class Refund(Base):

    __tablename__ = "refunds"

    id = Column(
        Integer,
        primary_key=True,
    )

    payment_id = Column(
        Integer,
        ForeignKey("payments.id"),
        nullable=False,
        unique=True,
    )

    request_id = Column(
        String(64),
        nullable=False,
        unique=True,
    )

    refund_reference = Column(
        String(100),
        nullable=False,
        unique=True,
    )

    webhook_event_id = Column(
        String(100),
        ForeignKey("webhook_events.event_id"),
        nullable=False,
        unique=True,
    )

    amount = Column(
        Numeric(12, 2),
        nullable=False,
    )

    reason = Column(
        String(255),
        nullable=False,
    )

    performed_by = Column(
        String(255),
        nullable=False,
    )

    refunded_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    payment = relationship("Payment")

    webhook_event = relationship("WebhookEvent")

    __table_args__ = (

        CheckConstraint(
            "amount > 0",
            name="chk_refund_positive_amount",
        ),

        CheckConstraint(
            "char_length(trim(reason)) >= 3",
            name="chk_refund_reason_length",
        ),

    )
