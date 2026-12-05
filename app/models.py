
from sqlalchemy import (
    Column, Integer, String, Numeric, Date,
    DateTime, ForeignKey, Boolean, JSON,
    CheckConstraint, Text, func, UniqueConstraint
)

from sqlalchemy.orm import relationship
from app.database import Base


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
            "status IN ('draft', 'paid', 'unpaid', 'void')"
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

    payment_date = Column(
        DateTime(timezone=True)
    )

    invoice = relationship(
        "Invoice",
        back_populates="payments"
    )

    __table_args__ = (
        CheckConstraint("amount > 0"),
        CheckConstraint(
            "status IN "
            "('pending', 'success', 'failed', 'refunded')"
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
