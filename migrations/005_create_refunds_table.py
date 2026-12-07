
"""
BillFlow Database Migration 005

Create persistent refund records and
database-level refund idempotency constraints.
"""

from sqlalchemy import inspect

from app.database import engine
from app.models import Refund


def upgrade() -> None:

    print("Starting migration 005...")

    with engine.begin() as connection:

        Refund.__table__.create(
            bind=connection,
            checkfirst=True,
        )

        inspector = inspect(connection)

        if not inspector.has_table("refunds"):

            raise RuntimeError(
                "Refund table creation failed"
            )

        print("Refund table verified successfully")

    print("Migration 005 completed successfully")


if __name__ == "__main__":

    upgrade()
