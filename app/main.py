import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from app.routers import billing
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import settings
from app.database import engine
from app.routers import auth, subscriptions, plans, customers
from app.routers import audit_logs

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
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