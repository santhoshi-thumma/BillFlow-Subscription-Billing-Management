
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Path
)
from fastapi.responses import StreamingResponse
from app.services.pdf_service import generate_invoice_pdf
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.routers.auth import require_admin

from app.schemas import (
    InvoiceGenerate,
    InvoiceResponse,
    InvoiceMonitoringStatus
)

from app.services import invoice_service


# ==========================================
# BILLFLOW - INVOICE MANAGEMENT ROUTER
# ==========================================

router = APIRouter(
    prefix="/invoices",
    tags=["Invoices"]
)


# ==========================================
# 1. GENERATE INVOICE
# ==========================================

@router.post(
    "/generate",
    response_model=InvoiceResponse,
    status_code=200,
    summary="Generate a subscription invoice",
    description=(
        "Generate an invoice for an active subscription. "
        "Returns the existing invoice if the billing "
        "cycle has already been invoiced with the same "
        "tax rate."
    )
)
def generate_invoice(
    data: InvoiceGenerate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):

    return invoice_service.generate_invoice(
        db=db,
        subscription_id=data.subscription_id,
        tax_rate=data.tax_rate,
        performed_by=current_user.email
    )


# ==========================================
# 2. LIST, SEARCH AND FILTER INVOICES
# ==========================================

@router.get(
    "",
    response_model=list[InvoiceResponse],
    summary="Retrieve and filter invoices",
    description=(
        "Retrieve invoices with search, status filters, "
        "customer filters, date ranges and pagination."
    )
)
def list_invoices(

    search: str | None = Query(
        default=None,
        max_length=255,
        description=(
            "Search by invoice number, customer name, "
            "email, company, plan or YYYY-MM-DD date"
        )
    ),

    status: InvoiceMonitoringStatus | None = Query(
        default=None,
        description="Filter by invoice monitoring status"
    ),

    customer_id: int | None = Query(
        default=None,
        gt=0,
        description="Filter by customer ID"
    ),

    subscription_id: int | None = Query(
        default=None,
        gt=0,
        description="Filter by subscription ID"
    ),

    date_from: date | None = Query(
        default=None,
        description="Start invoice date (YYYY-MM-DD)"
    ),

    date_to: date | None = Query(
        default=None,
        description="End invoice date (YYYY-MM-DD)"
    ),

    skip: int = Query(
        default=0,
        ge=0,
        description="Number of records to skip"
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
        description="Maximum number of records"
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin)
):

    return invoice_service.list_invoices(
        db=db,
        search=search,
        status=status.value if status else None,
        customer_id=customer_id,
        subscription_id=subscription_id,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=limit
    )


# ==========================================
# 3. GET INVOICE BY ID
# ==========================================

@router.get(
    "/{invoice_id}",
    response_model=InvoiceResponse,
    summary="Retrieve invoice by ID",
    description=(
        "Retrieve complete customer, plan, billing "
        "and financial information for an invoice."
    )
)
def get_invoice(

    invoice_id: int = Path(
        gt=0,
        description="Unique invoice ID"
    ),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_admin)
):

    return invoice_service.get_invoice(
        db=db,
        invoice_id=invoice_id
    )


@router.get(
    "/{invoice_id}/pdf",
    summary="Download invoice as PDF",
    description=(
        "Generate and download a professional PDF invoice "
        "using stored billing information."
    ),
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "Invoice PDF document",
            "content": {
                "application/pdf": {
                    "schema": {
                        "type": "string",
                        "format": "binary"
                    }
                }
            }
        }
    }
)
def download_invoice_pdf(
    invoice_id: int = Path(
        gt=0,
        description="Unique invoice ID"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):

    # Retrieve invoice from database
    invoice = invoice_service.get_invoice(
        db=db,
        invoice_id=invoice_id
    )

    # Generate PDF in memory
    pdf_buffer = generate_invoice_pdf(invoice)

    # Prepare download filename
    filename = f"BillFlow-Invoice-{invoice.id}.pdf"

    # Return downloadable PDF response
    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff"
        }
)
