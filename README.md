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
---

## Milestone 2 — Task 1: Invoice Generation

### Overview

BillFlow provides an integrated invoice management system
that supports manual and automatic invoice generation,
billing cycle tracking, tax calculation, PDF exports,
and system-generated audit logging.

### Implemented Features

- Automatic invoice generation for eligible active subscriptions.
- Unique invoice number generation.
- Monthly and yearly billing cycle support.
- Decimal-based monetary calculations.
- Configurable tax calculation.
- Invoice due date calculation.
- Duplicate invoice prevention per billing cycle.
- Customer and plan information snapshots.
- Invoice search, filtering, and pagination.
- Responsive invoice management dashboard.
- Professional PDF invoice downloads.
- Background billing scheduler using APScheduler.
- Automatic invoice creation audit logs.
- JWT-protected invoice management APIs.

### Technology Stack

| Component | Technology |
|---|---|
| Backend | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Authentication | JWT |
| Frontend | HTML, CSS, JavaScript |
| PDF Generation | ReportLab |
| Task Scheduling | APScheduler |
| Testing | Python unittest |
| Version Control | Git |

### Invoice Management APIs

| Method | Endpoint | Description |
|---|---|---|
| POST | /invoices/generate | Generate an invoice |
| GET | /invoices | List and filter invoices |
| GET | /invoices/{invoice_id} | Retrieve invoice details |
| GET | /invoices/{invoice_id}/pdf | Download invoice PDF |
| GET | /scheduler/status | Retrieve scheduler status |

All invoice management endpoints require authentication.

### Invoice Generation Workflow

```mermaid
flowchart TD
    A[Manual Request or Scheduled Job] --> B[Validate Subscription]
    B --> C{Active Subscription?}
    C -->|No| D[Reject or Skip]
    C -->|Yes| E[Retrieve or Create Billing Cycle]
    E --> F{Invoice Already Exists?}
    F -->|Yes| G[Return Existing Invoice or Skip]
    F -->|No| H[Calculate Subtotal and Tax]
    H --> I[Generate Unique Invoice Number]
    I --> J[Store Invoice]
    J --> K[Create Audit Log]
    K --> L[Display Invoice in Dashboard]
    L --> M[PDF Download]
```

### Invoice Calculation

The system uses Decimal arithmetic to maintain
monetary precision.

- Subtotal = Subscription plan price
- Tax amount = Subtotal x Tax rate / 100
- Total amount = Subtotal + Tax amount
- Payment due date = Invoice date + 7 days

Example:

| Description | Amount |
|---|---:|
| Business Monthly Plan | INR 1,799.00 |
| Tax at 18% | INR 323.82 |
| Total Invoice Amount | INR 2,122.82 |

The 18% tax rate is a configurable demonstration rate
and is not a jurisdiction-specific tax determination.

### Automatic Billing Configuration

Configure the following variables in the local `.env` file:

```env
BILLING_SCHEDULER_ENABLED=false
BILLING_SCHEDULER_INTERVAL_MINUTES=60
BILLING_SCHEDULER_TIMEZONE=UTC
BILLING_DEFAULT_TAX_RATE=18.00
BILLING_SYSTEM_ACTOR=system@billflow.local
```

The scheduler is disabled by default to prevent
unintended invoice generation during development.

When enabled, the scheduler checks eligible active
subscriptions at the configured interval.

Automatic invoice creation is recorded using the
system actor `system@billflow.local`.

### Dry-Run Billing Verification

The automatic billing service supports a dry-run mode
that identifies eligible subscriptions without creating
invoices or billing cycles.

```powershell
python -c "import json; from app.services.automatic_billing_service import run_automatic_billing; print(json.dumps(run_automatic_billing(dry_run=True), indent=4))"
```

### Running the Application

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Start the FastAPI application:

```powershell
python -m uvicorn app.main:app --port 8000
```

Application URLs:

- Sign In: http://127.0.0.1:8000/signin
- Home: http://127.0.0.1:8000/home
- Invoice Dashboard: http://127.0.0.1:8000/home/invoices
- Swagger API: http://127.0.0.1:8000/docs

### Automated Testing

Run the complete test suite:

```powershell
python -m unittest discover -s tests -v
```

Test coverage includes:

- Subscription lifecycle operations.
- Subscription state transitions.
- Billing cycle calculations.
- Audit logging.
- Invoice amount calculations.
- Invoice generation and validation.
- Invoice API authentication.
- PDF generation and download.
- Automatic billing eligibility.
- Scheduler configuration and lifecycle.
- Scheduler status API.

### Security and Data Integrity

- JWT authentication for protected APIs.
- Environment-based secret management.
- Database uniqueness constraints.
- Foreign key relationship validation.
- Invoice calculation validation.
- Transaction rollback on invoice creation failures.
- System-generated audit records.
- Scheduler disabled by default.

### Current Limitations

- Payment gateway integration is pending.
- Proration and plan change adjustments are pending.
- Automatic trial-to-active conversion is pending.
- Historical missed billing cycle recovery is limited.
- Multi-worker scheduler coordination requires further work.
- Tenant-level authorization requires further implementation.
- Tax compliance rules require jurisdiction-specific validation.

### Development Roadmap

- [x] Milestone 1 - Subscription Management
- [x] Milestone 2 Task 1 - Invoice Generation
- [ ] Milestone 2 Task 2 - Proration and Plan Change Logic
- [ ] Milestone 2 Task 3 - Mock Payment Gateway and Webhooks
- [ ] Advanced Tax Calculation and PDF Enhancements
- [ ] Milestone 3 - Admin Dashboard and Subscription Metrics

---