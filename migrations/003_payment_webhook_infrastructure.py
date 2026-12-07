"""
BillFlow - Subscription Billing Management

Migration 003
Payment and Webhook Infrastructure

Extends the existing payment table, updates invoice
status constraints and creates webhook event storage.

Existing financial records are preserved.
"""

import logging

from sqlalchemy import inspect, text

from app.database import engine
from app.models import WebhookEvent


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ============================================================
# PAYMENT TABLE MIGRATION
# ============================================================

def upgrade_payment_table(connection):

    logger.info("Updating payments table...")

    connection.execute(text("""
        ALTER TABLE payments
        ADD COLUMN IF NOT EXISTS
        request_id VARCHAR(64)
    """))

    connection.execute(text("""
        ALTER TABLE payments
        ADD COLUMN IF NOT EXISTS
        gateway_transaction_id VARCHAR(100)
    """))

    connection.execute(text("""
        ALTER TABLE payments
        ADD COLUMN IF NOT EXISTS
        failure_reason VARCHAR(255)
    """))

    connection.execute(text("""
        ALTER TABLE payments
        ADD COLUMN IF NOT EXISTS
        refunded_at TIMESTAMP WITH TIME ZONE
    """))

    inspector = inspect(connection)

    unique_constraints = (
        inspector.get_unique_constraints("payments")
    )

    unique_columns = {
        tuple(constraint["column_names"])
        for constraint in unique_constraints
    }

    if ("request_id",) not in unique_columns:

        connection.execute(text("""
            ALTER TABLE payments
            ADD CONSTRAINT uq_payment_request_id
            UNIQUE (request_id)
        """))

        logger.info(
            "Payment request ID constraint created."
        )

    if ("gateway_transaction_id",) not in unique_columns:

        connection.execute(text("""
            ALTER TABLE payments
            ADD CONSTRAINT uq_payment_gateway_transaction
            UNIQUE (gateway_transaction_id)
        """))

        logger.info(
            "Gateway transaction constraint created."
        )

    logger.info("Payments table updated successfully.")


# ============================================================
# INVOICE STATUS MIGRATION
# ============================================================

def upgrade_invoice_status(connection):

    logger.info("Checking invoice status constraints...")

    inspector = inspect(connection)

    constraints = inspector.get_check_constraints(
        "invoices"
    )

    status_constraints = []

    for constraint in constraints:

        definition = (
            constraint.get("sqltext") or ""
        ).lower()

        if (
            "status" in definition
            and "'draft'" in definition
            and "'paid'" in definition
            and "'unpaid'" in definition
            and "'void'" in definition
        ):
            status_constraints.append(constraint)

    if len(status_constraints) != 1:

        raise RuntimeError(
            "Expected exactly one invoice status "
            "constraint. Migration stopped for safety."
        )

    current_constraint = status_constraints[0]

    definition = (
        current_constraint.get("sqltext") or ""
    ).lower()

    if "'failed'" in definition:

        logger.info(
            "Invoice failed status already supported."
        )

        return

    constraint_name = current_constraint["name"]

    quoted_name = (
        connection.dialect.identifier_preparer
        .quote(constraint_name)
    )

    connection.execute(text(
        f"ALTER TABLE invoices "
        f"DROP CONSTRAINT {quoted_name}"
    ))

    connection.execute(text("""
        ALTER TABLE invoices
        ADD CONSTRAINT chk_invoice_payment_status
        CHECK (
            status IN (
                'draft',
                'paid',
                'unpaid',
                'void',
                'failed'
            )
        )
    """))

    logger.info(
        "Invoice status constraint updated successfully."
    )


# ============================================================
# WEBHOOK EVENT TABLE
# ============================================================

def create_webhook_table(connection):

    inspector = inspect(connection)

    if inspector.has_table("webhook_events"):

        logger.info(
            "Webhook events table already exists."
        )

        return

    WebhookEvent.__table__.create(
        bind=connection,
        checkfirst=True,
    )

    logger.info(
        "Webhook events table created successfully."
    )


# ============================================================
# MIGRATION EXECUTION
# ============================================================

def upgrade():

    logger.info("=" * 60)

    logger.info(
        "Starting BillFlow Migration 003"
    )

    logger.info("=" * 60)

    try:

        with engine.begin() as connection:

            upgrade_payment_table(connection)

            upgrade_invoice_status(connection)

            create_webhook_table(connection)

        logger.info("=" * 60)

        logger.info(
            "Migration 003 completed successfully."
        )

        logger.info("=" * 60)

    except Exception:

        logger.exception(
            "Migration failed. Database transaction "
            "rolled back."
        )

        raise


if __name__ == "__main__":

    upgrade()