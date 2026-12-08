import logging
from pathlib import Path
from app.routers import refunds
from app.routers import invoices
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from app.routers import billing
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from contextlib import asynccontextmanager
from fastapi import Depends
from app.models import User
from app.routers.auth import require_admin
from app.services.scheduler_service import (
    start_scheduler,
    stop_scheduler,
    get_scheduler_status
)
from app.routers import payments
from app.routers import webhooks
from app.config import settings
from app.database import engine
from app.routers import auth, subscriptions, plans, customers
from app.routers import audit_logs
from app.routers import dashboard
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
@asynccontextmanager
async def lifespan(app: FastAPI):

    try:

        # Start automatic billing scheduler
        # when the application starts.

        start_scheduler()

        yield

    finally:

        # Safely stop the scheduler
        # when the application shuts down.

        stop_scheduler()
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
    description=(
        "A REST API for managing subscription plans, "
        "customers, subscriptions, invoices and payments."
    ),
    docs_url="/docs",
    redoc_url="/redoc"
)


# Static files
app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)


# HTML templates
templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)


# Authentication APIs
app.include_router(auth.router)
app.include_router(subscriptions.router)
app.include_router(plans.router)
app.include_router(customers.router)
app.include_router(billing.router)
app.include_router(audit_logs.router)
app.include_router(invoices.router)
app.include_router(dashboard.router)
app.include_router(payments.router)
app.include_router(refunds.router)
app.include_router(webhooks.router)
# System API
@app.get("/", tags=["System"])
def root():
    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "message": "Welcome to Subscription Billing Management",
        "documentation": "/docs"
    }


# Database health check
@app.get("/health", tags=["System"])
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except SQLAlchemyError:
        logger.error("Database connection failed")

        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


# Signup page
@app.get(
    "/signup",
    response_class=HTMLResponse,
    include_in_schema=False
)
def signup_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="signup.html"
    )


# Signin page
@app.get(
    "/signin",
    response_class=HTMLResponse,
    include_in_schema=False
)
def signin_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="signin.html"
    )


# Home dashboard
@app.get(
    "/home",
    response_class=HTMLResponse,
    include_in_schema=False
)
def home_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="home.html"
    )
# Audit Log Viewer dashboard

@app.get(
    "/home/audit-logs",
    response_class=HTMLResponse,
    include_in_schema=False
)
def audit_logs_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="audit_logs.html"
    )
# ============================================================
# CUSTOMER 360 - BILLING HISTORY WORKSPACE
# ============================================================

@app.get(
    "/home/customer-history",
    include_in_schema=False,
)
def customer_history_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="customer_history.html",
    )
@app.get(
    "/home/payments",
    include_in_schema=False,
)
def payments_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="payments.html",
        context={},
    )
# Invoice management dashboard
@app.get(
    "/home/invoices",
    response_class=HTMLResponse,
    include_in_schema=False
)
def invoice_dashboard_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="invoices.html"
    )
# Subscription management dashboard
@app.get(
    "/home/subscriptions",
    response_class=HTMLResponse,
    include_in_schema=False
)
def subscriptions_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="subscriptions.html"
    )
# Audit Log Viewer dashboard

@app.get(
    "/home/audit-logs",
    response_class=HTMLResponse,
    include_in_schema=False
)
def audit_logs_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="audit_logs.html"
    )
@app.get(
    "/scheduler/status",
    tags=["Billing Scheduler"],
    summary="Retrieve automatic billing scheduler status",
    description=(
        "Returns scheduler configuration, running "
        "status and the next scheduled billing execution."
    )
)
def billing_scheduler_status(
    current_user: User = Depends(require_admin)
):

    return get_scheduler_status()