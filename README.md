# BillFlow — Subscription Billing Management System

A modular full-stack internship application using FastAPI, PostgreSQL and SQLAlchemy for subscription management, billing, simulated payments and administrative analytics.

**Status (8 December 2026):** All three milestones implemented; 704 automated regression tests passed in 4.371 seconds, with zero failures or errors. This is a development/demo system, not a production payment platform.

## Quick start (Windows)

From the project root, with PostgreSQL running and Python installed:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env # Only for a new installation; never overwrite an existing .env
```

Create a PostgreSQL database and configure DATABASE_URL, SECRET_KEY and PAYMENT_WEBHOOK_SECRET in .env using local credentials and unique secrets. URL-encode special characters in the database password. Initialize the schema using the project initialization module (`python -m app.init_db`) for a fresh database; for existing databases, inspect and apply the required migration modules in numerical order after taking a backup. Do not reset an existing database. Fresh-install and backup-restore procedures have not been independently revalidated in the final regression run.

```powershell
python -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000/signin. Public signup creates regular users only; administrator access must be provisioned through trusted database administration. Keep credentials and database backups private.

## Milestone 1 — Subscription Management

- Plan creation, retrieval, updates and archival.
- Customer records and subscription lifecycle management.
- Monthly/yearly billing cycles, trial periods and status transitions.
- Authentication, validation, database constraints and audit logging.

## Architecture

Browser UI (HTML/CSS/JavaScript, React/Recharts charts) → FastAPI routers → business services → SQLAlchemy ORM → PostgreSQL. Pydantic validates API data; JWT and RBAC protect business APIs. APScheduler handles optional automatic billing and ReportLab generates invoice PDFs.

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

- Real payment gateway integration is pending; simulated payments are implemented.
- Proration and plan change adjustments are implemented in Task 2.
- Automatic trial-to-active conversion is pending.
- Historical missed billing cycle recovery is limited.
- Multi-worker scheduler coordination requires further work.
- Tenant-level authorization requires further implementation.
- Tax compliance rules require jurisdiction-specific validation.

### Development Roadmap

- [x] Milestone 1 - Subscription Management
- [x] Milestone 2 Task 1 - Invoice Generation
- [x] Milestone 2 Task 2 - Proration and Plan Change Logic
- [x] Milestone 2 Task 3 - Mock Payment Gateway and Webhooks
- [x] Advanced Tax Calculation and PDF Enhancements
- [x] Milestone 3 - Admin Dashboard and Subscription Metrics

---
---

## Milestone 2 — Task 2: Proration and Plan Change Management

### Overview

BillFlow supports mid-cycle subscription upgrades and downgrades through a financial proration engine. The system calculates adjustments based on the unused portion of the current plan and the remaining cost of the newly selected plan.

The implementation preserves historical invoices, maintains financial adjustment records and provides detailed audit trails.

### Key Features

- Mid-cycle subscription upgrades and downgrades.
- Calendar-based proration calculations.
- Monthly and yearly billing cycle support.
- Decimal-based financial calculations.
- Real-time proration preview before confirmation.
- Financial adjustment history.
- Duplicate financial request protection.
- Stale preview detection when confirmation fields are supplied.
- Transactional subscription updates and audit logging.
- Original invoice preservation.
- Authenticated REST API endpoints.
- Responsive subscription management dashboard.

### Proration Calculation

Proration is calculated using the actual duration of the current billing cycle.

**Formula:**

```
Total Days = Renewal Date - Cycle Start Date

Remaining Days = Renewal Date - Effective Date

Unused Plan Credit =
    Old Plan Price × Remaining Days / Total Days

New Plan Charge =
    New Plan Price × Remaining Days / Total Days

Net Adjustment =
    New Plan Charge - Unused Plan Credit
```

Financial amounts are rounded to two decimal places using Decimal arithmetic and ROUND_HALF_UP.

### Example: Subscription Upgrade

| Parameter | Value |
|---|---:|
| Current Plan | Professional Plus |
| Current Plan Price | INR 1,199.00 |
| New Plan | Business |
| New Plan Price | INR 1,799.00 |
| Total Billing Days | 31 |
| Remaining Days | 30 |
| Unused Plan Credit | INR 1,160.32 |
| New Plan Charge | INR 1,740.97 |
| Net Adjustment | INR 580.65 |

The upgrade generates an additional financial adjustment of INR 580.65 before tax.

### Example: Subscription Downgrade

| Parameter | Value |
|---|---:|
| Current Plan | Business |
| New Plan | Professional Plus |
| Unused Plan Credit | INR 1,740.97 |
| New Plan Charge | INR 1,160.32 |
| Net Adjustment | INR -580.65 |
| Customer Credit | INR 580.65 |

The downgrade records a customer credit without modifying the original invoice.

### Adjustment Types

| Type | Description |
|---|---|
| Upgrade | New plan price is greater than the current billed plan price |
| Downgrade | New plan price is lower than the current billed plan price |
| Lateral | Both plans have the same price |

### System Architecture

```
Subscription Management Dashboard
              |
              v
       FastAPI REST API
              |
              v
      Proration Service
              |
              v
  Subscription and Plan Validation
              |
              v
    Financial Adjustment Engine
              |
              v
     Transaction Management
              |
              v
          PostgreSQL
              |
              +-- Subscriptions
              +-- Billing Cycles
              +-- Invoices
              +-- Proration Adjustments
              +-- Audit Logs
```

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /subscriptions | List and filter subscriptions |
| GET | /subscriptions/{id} | Retrieve complete subscription details |
| POST | /subscriptions/{id}/proration-preview | Calculate financial preview |
| POST | /subscriptions/{id}/change-plan | Execute subscription plan change |
| GET | /subscriptions/{id}/plan-changes | Retrieve financial adjustment history |

All endpoints require authentication.

### Proration Preview Request

```json
{
    "new_plan_id": 5
}
```

### Plan Change Confirmation Request

```json
{
    "new_plan_id": 5,
    "request_id": "billflow-upgrade-demo-001",
    "expected_old_plan_id": 2,
    "expected_net_amount": "580.65",
    "expected_effective_date": "2026-12-06"
}
```

The values above are illustrative. Confirmation values must match the latest preview generated for the selected subscription.

The three preview confirmation fields must be provided together when confirmation validation is requested.

### Database Design

The proration_adjustments table stores financial adjustment records.

| Column | Purpose |
|---|---|
| id | Unique adjustment identifier |
| subscription_id | Associated subscription |
| billing_cycle_id | Associated billing cycle |
| invoice_id | Original invoice reference |
| old_plan_id | Previous plan identifier |
| new_plan_id | Selected plan identifier |
| old_plan_name | Previous plan name snapshot |
| new_plan_name | Selected plan name snapshot |
| old_plan_price | Previous billed price |
| new_plan_price | Selected plan price |
| total_days | Total billing cycle duration |
| remaining_days | Unused billing cycle duration |
| credit_amount | Unused plan credit |
| charge_amount | Remaining new plan charge |
| net_amount | Final financial adjustment |
| adjustment_type | Upgrade, downgrade or lateral |
| request_id | Unique financial request identifier |
| effective_date | Effective plan change date |
| performed_by | User responsible for the operation |
| created_at | Adjustment creation timestamp |

Database constraints enforce financial consistency, valid adjustment types and unique request identifiers.

### Database Migration

For an existing BillFlow database, execute:

```bash
python -m migrations.002_create_proration_adjustments
```

The migration creates the proration adjustments table if it does not already exist.

### Transaction Protection

The plan change service performs the following operations:

1. Lock the subscription record.
2. Check for an existing financial request identifier.
3. Validate subscription eligibility.
4. Calculate the latest proration preview.
5. Validate supplied confirmation values.
6. Create the financial adjustment.
7. Update the subscription plan.
8. Generate a detailed audit log.
9. Commit the changes together.

Errors before a successful commit trigger transaction rollback.

### Subscription Management Dashboard

The subscription management interface is available at:

```
http://127.0.0.1:8000/home/subscriptions
```

Dashboard features include:

- Subscription search and status filtering.
- Customer and subscription details.
- Current plan information.
- Billing cycle information.
- Available plan selection.
- Financial adjustment preview.
- Plan change confirmation.
- Upgrade and downgrade history.
- Authentication and error notifications.

### Project Structure Additions

```
app/
├── services/
│   ├── proration_service.py
│   └── subscription_query_service.py
├── templates/
│   └── subscriptions.html
└── static/
    ├── subscriptions.css
    └── subscriptions.js

migrations/
└── 002_create_proration_adjustments.py

tests/
├── test_proration_service.py
├── test_plan_change_service.py
├── test_proration_api.py
└── test_subscription_query_api.py
```

### Automated Testing

Milestone 2 Task 2 introduces 164 automated test cases.

| Testing Module | Test Cases |
|---|---:|
| Proration calculations | 24 |
| Billing cycle calculations | 13 |
| Plan change service | 10 |
| Proration Preview API | 21 |
| Plan Change API | 23 |
| Plan Change History API | 18 |
| Transaction protection | 13 |
| Subscription retrieval and security | 42 |
| **Total** | **164** |

Run all Task 2 tests:

```bash
python -m unittest tests.test_proration_service tests.test_plan_change_service tests.test_proration_api tests.test_subscription_query_api -v
```

Run the complete application regression suite:

```bash
python -m unittest discover -s tests -v
```

### Security and Validation

- JWT-based authentication.
- Request schema validation.
- Financial decimal precision validation.
- Archived plan restrictions.
- Subscription status validation.
- Pagination limits.
- Search wildcard escaping.
- Duplicate financial request protection.
- Database transaction rollback handling.
- Detailed audit logging.

### Current Limitations and Future Enhancements

- Mid-cycle financial plan changes require matching billing intervals.
- Financial proration applies to active subscriptions.
- Trial plan changes retain their non-financial behaviour.
- Persistent duplicate request protection currently applies to financial adjustments.
- Preview confirmation fields remain optional for API compatibility.
- Proration adjustments are recorded separately from historical invoices.
- Financial adjustments are calculated before tax.
- Payment collection and customer credit settlement require further integration.
- Administrator RBAC is implemented; customer-level data isolation requires future implementation.
- Automated mock tests do not replace real database concurrency and transaction integration testing.

### Milestone Status

Milestone 2 Task 2 implementation and regression verification are complete for the current internship development scope.

Mock Payment Gateway and Webhook Integration is documented in the next section.

---

---

## Milestone 2 - Task 3: Mock Payment Gateway and Webhooks

### Overview

BillFlow includes an integrated mock payment gateway,
secure webhook processing, payment transaction management,
full refunds, and a dedicated financial operations dashboard.

### Implemented Features

- Mock payment processing with simulated success and failure.
- Mock Card, Mock UPI, and Mock Net Banking methods.
- Automatic invoice payment status updates.
- Subscription lifecycle updates based on payment outcomes.
- HMAC-SHA256 webhook signature verification.
- Webhook timestamp validation and replay protection.
- Payment and refund request idempotency.
- Transactional payment and refund processing.
- Persistent webhook event history.
- Persistent refund records.
- Financial summary and payment success rate calculations.
- Payment history search, filtering, and pagination.
- Detailed payment transaction information.
- Responsive payment management dashboard.
- JWT-authenticated payment management endpoints.
- Financial audit logging.
- Automated business logic and regression tests.

### Payment API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /payments/process | Process an invoice payment |
| GET | /payments | Retrieve payment history |
| GET | /payments/summary | Retrieve financial summary |
| GET | /payments/{payment_id} | Retrieve payment details |
| POST | /payments/{payment_id}/refund | Process a full refund |
| POST | /webhooks/payment | Process signed webhook events |

### Payment Dashboard

The payment management dashboard is available at:

http://127.0.0.1:8000/home/payments

The dashboard provides:

- Gross collections
- Total refunds
- Net collections
- Payment success rate
- Transaction status statistics
- Searchable payment history
- Payment details
- Refund confirmation interface

### Payment Lifecycle

Pending payments can transition to successful or failed.

Successful payments can transition to refunded.

Failed and refunded payments are terminal states.

### Financial Calculations

Gross Collections = Successful + Refunded Payment Amounts

Net Collections = Gross Collections - Total Refunds

Payment Success Rate =
( Successful Count + Refunded Count )
/ Completed Payment Count * 100

Pending payments are excluded from the success rate.

### Database Migrations

Run the following migrations in sequence when setting
up an existing database that requires these upgrades.

```powershell
python -m migrations.005_create_refunds_table
```

Earlier payment and webhook migrations must already
have been applied.

### Automated Testing

Run payment tests:

```powershell
python -m unittest discover -s tests -p "test_payment_*.py" -v
```

Run webhook tests:

```powershell
python -m unittest discover -s tests -p "test_webhook_*.py" -v
```

Run the complete regression test suite:

```powershell
python -m unittest discover -s tests -v
```

### Security and Financial Integrity

- JWT authentication protects payment management APIs.
- HMAC signatures authenticate external webhook requests.
- Timestamp validation limits webhook replay windows.
- Unique request identifiers prevent duplicate operations.
- Database constraints protect financial records.
- Database transactions maintain consistent financial states.
- Audit logs record financial state changes.
- Sensitive configuration is stored in environment variables.

### Current Limitations

- Payments and refunds are simulated.
- Only full refunds are supported.
- INR is the supported currency.
- No real payment gateway is connected.
- Administrator-only financial authorization is implemented.
- Concurrent refund integration testing remains pending.
- Successful refund execution through the browser requires
  additional testing with an eligible payment.
- New external refund events are rejected; refunds must
  originate from the refund management API.

---

---

## Milestone 2 - Task 5: Tax Calculation and PDF Invoice Generation

### Implemented Features

- Configurable invoice tax percentage.
- Decimal-based financial calculations.
- Automatic subtotal, tax and total calculation.
- Persistent invoice tax information.
- Professional BillFlow PDF invoices.
- Customer and subscription information in PDFs.
- Invoice status displayed in generated PDFs.
- Authenticated PDF download functionality.
- Invoice and PDF automated tests.

### Financial Formulas

Tax Amount = Subtotal × Tax Rate / 100

Total Amount = Subtotal + Tax Amount

### Example

Subtotal: INR 1,799.00

Tax Rate: 18%

Tax Amount: INR 323.82

Total Amount: INR 2,122.82

### Implementation Files

- app/services/invoice_service.py
- app/services/pdf_service.py

### Automated Testing

- tests/test_invoice_api.py
- tests/test_invoice_service.py
- tests/test_pdf_api.py
- tests/test_pdf_service.py

### Limitations

- Tax rates are configurable demonstration values.
- Jurisdiction-specific tax compliance is not implemented.
- PDF invoices are computer-generated billing documents.

---

---

## Milestone 3 - Task 1: Admin Dashboard and Subscription Metrics

### Overview

BillFlow provides a live business analytics dashboard
for monitoring subscription performance, recurring
revenue, payment collections and financial activity.

### Implemented Features

- Total customer statistics.
- Active and cancelled subscription statistics.
- Available subscription plan statistics.
- Monthly recurring revenue (MRR).
- Annual recurring revenue (ARR).
- Lifetime subscription cancellation ratio.
- Historical trial conversion analytics.
- Revenue distribution by subscription plan.
- Subscription lifecycle distribution.
- Gross payment collections.
- Total refunds and net collections.
- Outstanding invoice balances.
- Recent business activity.
- Responsive analytics dashboard.
- Revenue bar chart and subscription donut chart.
- Manual dashboard refresh.
- JWT-authenticated analytics APIs.
- Automated service and API tests.

### Dashboard API Endpoints

| Method | Endpoint |
|--------|----------|
| GET | /dashboard/summary |
| GET | /dashboard/revenue-by-plan |
| GET | /dashboard/subscription-metrics |
| GET | /dashboard/recent-activity |

### Financial Formulas

Monthly Recurring Revenue:

Monthly plan prices + Annual plan prices divided by 12,
summed across active subscriptions.

Annual Recurring Revenue:

ARR = MRR x 12

Lifetime Cancellation Ratio:

Cancelled subscriptions / Total subscriptions x 100

Trial Conversion Rate:

Recorded trial-to-active conversions /
Recorded trial subscriptions x 100

Net Collections:

Gross collections - Total refunds

### Implementation Files

- app/services/dashboard_service.py
- app/routers/dashboard.py
- app/static/dashboard.css
- app/static/dashboard.js
- app/static/auth.js
- app/templates/home.html
- tests/test_dashboard_service.py
- tests/test_dashboard_api.py

### Automated Testing

Run dashboard tests:

python -m unittest discover -s tests -p "test_dashboard_*.py" -v

Run complete regression tests:

python -m unittest discover -s tests -v

### Security

- JWT authentication protects analytics endpoints.
- Dashboard operations are read-only.
- User session verification precedes analytics loading.
- Dynamic frontend content uses safe text rendering.

### Current Limitations

- Administrator-specific role authorization is implemented.
- Churn represents a lifetime cancellation ratio.
- Trial conversion depends on available audit history.
- MRR represents estimated recurring revenue.
- React and Recharts are integrated through a locally served bundle.

---

## Milestone 3 - Recharts Dashboard Integration

BillFlow provides an interactive business analytics
dashboard using React and Recharts.

### Dashboard Features

- Total customers and available plans
- Active and cancelled subscriptions
- Monthly Recurring Revenue (MRR)
- Annual Recurring Revenue (ARR)
- Churn rate and trial conversion rate
- Gross collections and total refunds
- Net collections and outstanding invoices
- Interactive revenue bar chart
- Subscription distribution donut chart
- Recent business activity
- Manual dashboard refresh
- Responsive dashboard interface
- JWT-authenticated API requests

### Frontend Technologies

- React
- React DOM
- Recharts
- Esbuild
- Node.js
- npm

### Build Frontend Charts

Run the following commands from the project directory:

    cd frontend
    npm ci
    npm run build
    cd ..

The generated JavaScript bundle is stored at:

    app/static/dashboard-charts.bundle.js

FastAPI serves the generated bundle locally.
No external CDN is required during application use.

### Run the Application

    python -m uvicorn app.main:app --port 8000

### Application URLs

- Dashboard: http://127.0.0.1:8000/home
- Sign in: http://127.0.0.1:8000/signin
- API documentation: http://127.0.0.1:8000/docs

### Dashboard API Endpoints

- GET /dashboard/summary
- GET /dashboard/revenue-by-plan
- GET /dashboard/subscription-metrics
- GET /dashboard/recent-activity
---
## Role-Based Access Control (RBAC)

BillFlow implements Role-Based Access Control to protect
sensitive subscription, billing, payment, and customer data.

### Supported User Roles

| Feature | Administrator | Regular User |
|---|---|---|
| Sign in and sign out | Yes | Yes |
| View own profile | Yes | Yes |
| Business analytics dashboard | Yes | No |
| Manage plans | Yes | No |
| Manage customers | Yes | No |
| Manage subscriptions | Yes | No |
| Generate billing cycles | Yes | No |
| Manage invoices | Yes | No |
| Process payments and refunds | Yes | No |
| View audit logs | Yes | No |
| View scheduler status | Yes | No |

### Security Architecture

- JWT-based authentication.
- Argon2 password hashing.
- Database-backed user roles.
- Administrator-only API authorization.
- Default regular user role for public registrations.
- Protection against signup privilege escalation.
- Inactive account authentication restrictions.
- Role-based dashboard rendering.
- Restricted frontend navigation.
- Backend enforcement of access permissions.
- HMAC-based payment webhook authentication.

### Authorization Responses

| HTTP Status | Description |
|---|---|
| 200 OK | Authorized successful request |
| 401 Unauthorized | Missing or invalid authentication |
| 403 Forbidden | Insufficient user privileges |

### Database Migration

Existing installations must apply the user role migration:

```bash
python -m migrations.006_add_user_roles
```

Newly registered users receive the `user` role by default.

Administrator privileges must be assigned through a trusted
database administration process, never through public signup.

### Automated Security Testing

Run dedicated RBAC tests:

```bash
python -m unittest discover -s tests -p "test_rbac_api.py" -v
```

Run the complete application test suite:

```bash
python -m unittest discover -s tests -v
```

### Verified Test Results

- Historical RBAC-stage regression tests: 603 passed.
- Dedicated RBAC tests: 9 passed.
- Scheduler API tests: 19 passed.
- Manual RBAC security checks: 49 passed.
- Regression failures: 0.
- Regression errors: 0.

The RBAC and scheduler automated tests are included in the
603-test regression suite.

### Security Limitations

- JWT logout removes the client-side token but does not
  revoke previously issued tokens.
- Payment gateway operations use a simulated gateway.
- Production deployment requires HTTPS, secure secret
  management, and additional security auditing.

---

---

## Milestone 3 - Task 2: Invoice Management and Failed Payment Monitoring

### Overview

BillFlow provides an integrated financial monitoring workspace
that enables administrators to track invoices, payment transactions,
unresolved payment failures and completed refunds.

### Implemented Features

#### 1. Invoice Status Board

- Monitor draft, unpaid, paid, failed, refunded and void invoices.
- Search invoices by invoice number and customer information.
- Filter invoices by status and date range.
- View detailed invoice information.
- Preserve existing PDF invoice download functionality.
- Display refunded invoices using a derived monitoring status
  without changing their underlying financial status.

#### 2. Payment Status Tracking

- View payment transaction history.
- Display invoice numbers and gateway transaction references.
- Monitor payment amounts, methods, statuses and payment dates.
- Search and filter payment records.
- View detailed transaction information.
- Monitor gross collections, refunds, net collections and
  payment success rate.

#### 3. Failed Payment Queue

- Identify unresolved failed payment transactions.
- Exclude failures superseded by newer payment attempts.
- Display customer information and payment failure reasons.
- Track total payment attempts and retry attempt counts.
- Calculate the next eligible retry date.
- Display colour-coded retry eligibility statuses:
  - Waiting
  - Ready
  - Exhausted

#### 4. Retry Policy

| Failure attempt | Next retry delay |
|-----------------|------------------|
| First failure   | 24 hours         |
| Second failure  | 48 hours         |
| Third failure   | 72 hours         |
| Fourth failure  | Retry exhausted  |

A maximum of three retries is used for monitoring purposes.
Retry eligibility is advisory and does not automatically
execute or enforce payment retries.

#### 5. Refund History

- View completed refund records.
- Display refund IDs and references.
- Display associated invoices and customer information.
- Monitor refund amounts, reasons and issued dates.
- Identify the administrator who processed the refund.
- Search and filter refund records.
- Maintain read-only refund history for financial transparency.

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /invoices | Invoice status monitoring |
| GET | /invoices/{invoice_id} | Invoice details |
| GET | /payments | Payment transaction history |
| GET | /payments/summary | Financial payment summary |
| GET | /payments/{payment_id} | Payment details |
| GET | /payments/failed | Unresolved failed payment queue |
| GET | /refunds | Completed refund history |

All financial monitoring endpoints require administrator access.

### Frontend Architecture

The Payment Management workspace contains three integrated tabs:

1. Transaction History
2. Failed Payment Queue
3. Refund History

Each monitoring section supports relevant search filters,
date filters, pagination controls and empty-state messages.

### Security

- JWT-based authentication.
- Administrator-only financial monitoring.
- Backend role-based authorization.
- Frontend role-based access restrictions.
- Secure password hashing.
- Signing key rotation verified.
- Environment credentials excluded from Git.
- Earlier temporary security testing accounts deactivated; final Task 3 test-account cleanup is pending.

### Testing and Validation

- Historical Task 2 regression suite: 666 tests passed.
- Failed payment retry policy tested.
- Refund history service and API tested.
- PostgreSQL query verification completed.
- Browser search and date filtering verified.
- Retry status rendering verified using temporary frontend data.
- Administrator and regular user access restrictions verified.
- New password acceptance and old password rejection verified.
- Server-side JWT authentication checks passed.

### Current Limitations

- Payment processing uses a simulated payment gateway.
- Automatic payment retries are not implemented.
- Retry attempts are calculated from recorded invoice payment attempts.
- Multi-page browser pagination requires additional testing.
- Live failed-payment rendering through the browser API requires
  further end-to-end testing.
- PDF download regression requires additional browser verification.
- Actual pre-rotation JWT replay was not performed.

### Task Status

Milestone 3 - Task 2 implementation completed, with the
remaining verification limitations documented above.

---

## Milestone 3 — Task 3: Audit Log Viewer and Customer Billing History

### Features

- Administrator-only audit log viewer with customer, entity type, entity ID, action, actor and inclusive UTC date filters.
- Pagination, refresh and old/new JSON detail inspection.
- Customer 360 workspace with customer profile, financial and activity summary cards.
- Chronological subscription, invoice, payment and refund timeline, with event-type filtering and reversible sorting.
- Subscription history showing historical plan transitions, prices, lifecycle events and recorded proration adjustments.
- Refund event deduplication and fallback events from billing records when audit history is missing.
- Empty states, request validation and stale-response protection in the frontend.

### API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /audit-logs | Filter and paginate audit records |
| GET | /audit-logs/{log_id} | Inspect individual audit record |
| GET | /customers/{customer_id}/billing-history | Customer billing timeline |
| GET | /customers/{customer_id}/activity-summary | Financial and activity totals |
| GET | /subscriptions/{subscription_id}/history | Subscription and plan change history |

All five endpoints require administrator access. Missing authentication returns 401; insufficient privileges return 403. Invalid IDs return 422; missing individual records return 404. An unknown customer filter on the audit list returns an empty result.

Audit list query parameters: `customer_id`, `entity_type`, `entity_id`, `action`, `performed_by`, `from_date`, `to_date`, `skip`, `limit`. Dates use YYYY-MM-DD and UTC boundaries. Customer association is resolved through the related billing entities rather than a direct customer ID column in audit logs.

### Financial definitions

- Total billed: paid, unpaid and failed invoice totals, excluding draft and void invoices.
- Total paid: gross successful and refunded payment amounts.
- Total refunded: recorded refund amounts.
- Net paid: total paid minus total refunded.
- Outstanding: unpaid and failed invoice totals.
- Successful payment count excludes payments currently marked refunded.
- All financial amounts use Decimal and INR; historical proration is displayed separately from invoice totals.

### Implementation files

- `app/services/customer_history_service.py`
- `app/services/audit_service.py`
- `app/routers/audit_logs.py`, `customers.py`, `subscriptions.py`
- `app/schemas.py`
- `app/templates/audit_logs.html`, `customer_history.html`
- `app/static/audit_logs.css`, `audit_logs.js`, `customer_history.css`, `customer_history.js`
- `tests/test_audit_logs.py`, `test_customer_history.py`, `test_customer_history_api.py`

### Final regression results — 8 December 2026

| Test suite | Passed |
|---|---:|
| Audit Log API | 21 |
| Customer History service | 19 |
| Customer History API | 13 |
| Complete regression suite (includes the above) | **704** |

38 new tests were added in Task 3. The complete suite ran in 4.371 seconds with zero failures and errors.

```powershell
python -m unittest discover -s tests -v
```

Manual browser verification covered customer selection, financial summaries, empty customer states, timeline filters, subscription history, audit pagination, date filters and role restrictions. Mocked automated tests do not establish exhaustive database concurrency or browser coverage. The Starlette/httpx deprecation warning remains non-blocking.

### Mentor demonstration

Start PostgreSQL and Uvicorn, then sign in using an authorized administrator account. Do not expose passwords or tokens during the demonstration.

| Screen | Local URL | Demonstration |
|---|---|---|
| Dashboard | http://127.0.0.1:8000/home | MRR, ARR, charts and recent activity |
| Subscriptions | http://127.0.0.1:8000/home/subscriptions | Lifecycle, plan changes and proration preview |
| Invoices | http://127.0.0.1:8000/home/invoices | Invoice totals, status and PDF export |
| Payments | http://127.0.0.1:8000/home/payments | Transactions, failed payment queue and refunds |
| Audit Logs | http://127.0.0.1:8000/home/audit-logs | Filters and old/new audit values |
| Customer 360 | http://127.0.0.1:8000/home/customer-history | Financial summary, timeline and subscription history |
| Swagger | http://127.0.0.1:8000/docs | API schemas and authorized requests |

Use a regular account separately to demonstrate restricted access. Prefer existing demo records and read-only operations to avoid changing financial data before evaluation.

### Remaining limitations

- Full customer timelines are loaded without server-side pagination; very large histories need optimization.
- Subscription history currently loads customer history before filtering to the selected subscription.
- Historical plan names may fall back to the current catalogue when snapshots are missing. Missing historical financial values are not invented.
- Audit timestamps without timezone information are interpreted as UTC.
- Real gateway settlement, partial refunds, automatic payment retries, tenant isolation, production deployment hardening and comprehensive concurrency testing remain outside the current verified scope.
- Final backup, test-account cleanup and submission packaging are separate release-preparation steps; they are not implied by the passing regression suite.
