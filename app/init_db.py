from app.database import Base, engine
from app import models


def initialize_database():
    print("Connecting to PostgreSQL...")

    Base.metadata.create_all(bind=engine)

    print("Database tables created successfully!")

    print("\nRegistered tables:")

    for table_name in sorted(Base.metadata.tables):
        print(f" - {table_name}")


if __name__ == "__main__":
    initialize_database()