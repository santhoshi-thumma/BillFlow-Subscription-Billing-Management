# Subscription Billing Management System

A modular REST API application developed using FastAPI, PostgreSQL and SQLAlchemy for managing subscription-based billing operations.

## Technology Stack

- Python
- FastAPI
- PostgreSQL 17
- SQLAlchemy ORM
- Psycopg
- Pydantic
- Uvicorn
- Git

## Task 1: Project Setup

- Modular FastAPI application structure
- PostgreSQL database connectivity
- SQLAlchemy ORM configuration
- Environment-based configuration
- Swagger and ReDoc API documentation
- Database health monitoring

## Running the Application

Activate the virtual environment, install the dependencies from requirements.txt, and configure the .env file using .env.example as a template.

Start the application using:

`python -m uvicorn app.main:app --reload`

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | / | Application information |
| GET | /health | Database connectivity check |
| GET | /docs | Swagger API documentation |
| GET | /redoc | ReDoc API documentation |

## Security

Database credentials are stored in environment variables and excluded from version control.