"""
Milestone 2 - Task 2
Database migration: Create proration_adjustments table.

This migration creates the new proration adjustment table
without modifying existing billing records.
"""

import logging

from sqlalchemy import inspect

from app.database import engine
from app.models import ProrationAdjustment


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def upgrade() -> None:
    table_name = ProrationAdjustment.__tablename__

    logger.info("Starting database migration.")

    with engine.begin() as connection:
        inspector = inspect(connection)

        if inspector.has_table(table_name):
            logger.info(
                "Table '%s' already exists. No changes made.",
                table_name,
            )
            return

        ProrationAdjustment.__table__.create(
            bind=connection,
            checkfirst=True,
        )

        logger.info(
            "Table '%s' created successfully.",
            table_name,
        )

    logger.info("Database migration completed successfully.")


if __name__ == "__main__":
    try:
        upgrade()

    except Exception:
        logger.exception("Database migration failed.")
        raise