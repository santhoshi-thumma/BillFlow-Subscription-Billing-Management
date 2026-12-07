"""
BillFlow - Subscription Billing Management

Migration 004
Payment Integrity Protection

Prevents multiple successful payments
for the same invoice.
"""

import logging

from sqlalchemy import text

from app.database import engine


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def upgrade():

    logger.info(
        "Starting BillFlow Migration 004"
    )

    try:

        with engine.begin() as connection:

            # Prevent concurrent payment writes
            # during the integrity verification.
            connection.execute(text("""
                LOCK TABLE payments
                IN SHARE MODE
            """))

            # Check existing duplicate payments.
            duplicates = connection.execute(text("""
                SELECT
                    invoice_id,
                    COUNT(*) AS payment_count
                FROM payments
                WHERE status = 'success'
                GROUP BY invoice_id
                HAVING COUNT(*) > 1
            """)).all()

            if duplicates:

                raise RuntimeError(
                    "Duplicate successful payments "
                    "detected. Migration stopped."
                )

            logger.info(
                "No duplicate successful payments found."
            )

            # Create database-level protection.
            connection.execute(text("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                uq_payment_success_per_invoice
                ON payments (invoice_id)
                WHERE status = 'success'
            """))

            logger.info(
                "Unique successful payment index created "
                "or already exists."
            )

        logger.info(
            "Migration 004 completed successfully."
        )

    except Exception:

        logger.exception(
            "Migration 004 failed. "
            "Database transaction rolled back."
        )

        raise


if __name__ == "__main__":

    upgrade()