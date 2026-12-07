"""
BillFlow - Database Migration 006

Add role-based access control to the users table.

Milestone 3 - Administrator Authorization
"""

from sqlalchemy import text

from app.database import engine


def upgrade():

    with engine.begin() as connection:

        connection.execute(text("""
            ALTER TABLE public.users
            ADD COLUMN IF NOT EXISTS role
            VARCHAR(20) NOT NULL DEFAULT 'user';
        """))

        connection.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1
                    FROM pg_constraint
                    WHERE conname = 'ck_users_role'
                    AND conrelid = 'public.users'::regclass
                ) THEN
                    ALTER TABLE public.users
                    ADD CONSTRAINT ck_users_role
                    CHECK (role IN ('admin', 'user'));
                END IF;
            END $$;
        """))

    print("Migration 006 completed successfully.")
    print("User role column is available.")
    print("Existing user accounts have been preserved.")


if __name__ == "__main__":
    upgrade()