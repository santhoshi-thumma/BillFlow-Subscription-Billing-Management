
"""
BillFlow PDF Invoice Service.

Generates professional PDF invoices using
stored subscription billing records.
"""

from io import BytesIO
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether
)

from app.models import Invoice


# ==========================================
# BILLFLOW BRAND CONFIGURATION
# ==========================================

PRIMARY = colors.HexColor("#4F46E5")
NAVY = colors.HexColor("#101D35")
TEXT = colors.HexColor("#17233C")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#E2E8F0")
BACKGROUND = colors.HexColor("#F8FAFC")
LIGHT_PRIMARY = colors.HexColor("#EEF2FF")

WHITE = colors.white


STATUS_COLORS = {
    "paid": colors.HexColor("#15803D"),
    "unpaid": colors.HexColor("#B45309"),
    "draft": colors.HexColor("#475569"),
    "void": colors.HexColor("#B91C1C")
}


# ==========================================
# FORMATTING UTILITIES
# ==========================================

def format_money(value) -> str:
    """Format monetary values without float conversion."""

    amount = Decimal(str(value))

    return f"INR {amount:,.2f}"


def format_date(value) -> str:
    """Format invoice dates."""

    if value is None:
        return "Not specified"

    return value.strftime("%d %B %Y")


def safe_text(value) -> str:
    """Escape dynamic text for ReportLab paragraphs."""

    if value is None or value == "":
        return "Not specified"

    return escape(str(value))


# ==========================================
# PDF TEXT STYLES
# ==========================================

def create_styles() -> dict:

    return {

        "brand": ParagraphStyle(
            name="BillFlowBrand",
            fontName="Helvetica-Bold",
            fontSize=27,
            leading=33,
            textColor=PRIMARY
        ),

        "subtitle": ParagraphStyle(
            name="BillFlowSubtitle",
            fontName="Helvetica",
            fontSize=9,
            leading=14,
            textColor=MUTED
        ),

        "title": ParagraphStyle(
            name="InvoiceTitle",
            fontName="Helvetica-Bold",
            fontSize=24,
            leading=30,
            textColor=NAVY,
            alignment=TA_RIGHT
        ),

        "label": ParagraphStyle(
            name="InvoiceLabel",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=14,
            textColor=MUTED,
            spaceAfter=5
        ),

        "body": ParagraphStyle(
            name="InvoiceBody",
            fontName="Helvetica",
            fontSize=10,
            leading=16,
            textColor=TEXT,
            splitLongWords=True
        ),

        "bold": ParagraphStyle(
            name="InvoiceBold",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=17,
            textColor=TEXT
        ),

        "right": ParagraphStyle(
            name="InvoiceRight",
            fontName="Helvetica",
            fontSize=10,
            leading=16,
            textColor=TEXT,
            alignment=TA_RIGHT
        ),

        "table_header": ParagraphStyle(
            name="InvoiceTableHeader",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=14,
            textColor=WHITE
        ),

        "table_header_right": ParagraphStyle(
            name="InvoiceTableHeaderRight",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=14,
            textColor=WHITE,
            alignment=TA_RIGHT
        ),

        "total_label": ParagraphStyle(
            name="InvoiceTotalLabel",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=19,
            textColor=PRIMARY
        ),

        "total_amount": ParagraphStyle(
            name="InvoiceTotalAmount",
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=22,
            textColor=PRIMARY,
            alignment=TA_RIGHT
        ),

        "note": ParagraphStyle(
            name="InvoiceNote",
            fontName="Helvetica",
            fontSize=9,
            leading=14,
            textColor=MUTED,
            alignment=TA_LEFT
        )
    }


# ==========================================
# PAGE FOOTER
# ==========================================

def draw_footer(canvas, document):

    canvas.saveState()

    page_width, _ = A4

    canvas.setStrokeColor(BORDER)

    canvas.setLineWidth(0.7)

    canvas.line(
        42,
        52,
        page_width - 42,
        52
    )

    canvas.setFont("Helvetica", 8)

    canvas.setFillColor(MUTED)

    canvas.drawString(
        42,
        37,
        "BillFlow | Subscription Billing Management"
    )

    canvas.drawRightString(
        page_width - 42,
        37,
        f"Page {document.page}"
    )

    canvas.restoreState()


# ==========================================
# MAIN PDF GENERATION FUNCTION
# ==========================================

def generate_invoice_pdf(invoice: Invoice) -> BytesIO:
    """
    Generate an invoice PDF in memory.

    Uses stored invoice values rather than
    recalculating historical billing amounts.
    """

    buffer = BytesIO()

    styles = create_styles()

    page_width, _ = A4

    content_width = page_width - 84

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=42,
        bottomMargin=70,
        title=f"BillFlow Invoice {invoice.invoice_number}",
        author="BillFlow",
        subject="Subscription Billing Invoice"
    )

    elements = []


    # ======================================
    # BRAND HEADER
    # ======================================

    status = str(invoice.status).lower()

    status_color = STATUS_COLORS.get(
        status,
        MUTED
    )

    status_style = ParagraphStyle(
        name="InvoiceStatus",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=16,
        textColor=status_color,
        alignment=TA_RIGHT
    )

    header = Table(
        [
            [
                Paragraph(
                    "BillFlow",
                    styles["brand"]
                ),

                Paragraph(
                    "INVOICE",
                    styles["title"]
                )
            ],
            [
                Paragraph(
                    "Subscription Billing Management",
                    styles["subtitle"]
                ),

                Paragraph(
                    safe_text(status.upper()),
                    status_style
                )
            ]
        ],
        colWidths=[
            content_width * 0.60,
            content_width * 0.40
        ]
    )

    header.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 1), (-1, 1), 2, PRIMARY)
        ])
    )

    elements.append(header)

    elements.append(Spacer(1, 22))


    # ======================================
    # INVOICE IDENTIFICATION
    # ======================================

    elements.append(
        Paragraph(
            "INVOICE NUMBER",
            styles["label"]
        )
    )

    elements.append(
        Paragraph(
            safe_text(invoice.invoice_number),
            styles["body"]
        )
    )

    elements.append(Spacer(1, 20))


    # ======================================
    # CUSTOMER AND INVOICE INFORMATION
    # ======================================

    customer_information = [

        Paragraph(
            "BILL TO",
            styles["label"]
        ),

        Paragraph(
            safe_text(invoice.customer_name),
            styles["bold"]
        ),

        Paragraph(
            safe_text(invoice.company_name),
            styles["body"]
        ),

        Paragraph(
            safe_text(invoice.customer_email),
            styles["body"]
        ),

        Paragraph(
            f"Customer ID: {invoice.customer_id}",
            styles["subtitle"]
        )
    ]

    invoice_information = [

        Paragraph(
            "INVOICE DATE",
            styles["label"]
        ),

        Paragraph(
            format_date(invoice.invoice_date),
            styles["body"]
        ),

        Spacer(1, 8),

        Paragraph(
            "PAYMENT DUE",
            styles["label"]
        ),

        Paragraph(
            format_date(invoice.due_date),
            styles["body"]
        )
    ]

    information_table = Table(
        [
            [
                customer_information,
                invoice_information
            ]
        ],
        colWidths=[
            content_width * 0.60,
            content_width * 0.40
        ]
    )

    information_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), BACKGROUND),
            ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 14),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14)
        ])
    )

    elements.append(information_table)

    elements.append(Spacer(1, 24))


    # ======================================
    # SUBSCRIPTION INFORMATION
    # ======================================

    elements.append(
        Paragraph(
            "SUBSCRIPTION DETAILS",
            styles["label"]
        )
    )

    elements.append(
        Paragraph(
            f"Subscription ID: {invoice.subscription_id}"
            f" | Billing Cycle ID: {invoice.billing_cycle_id}",
            styles["body"]
        )
    )

    elements.append(Spacer(1, 14))


    # ======================================
    # INVOICE LINE ITEMS
    # ======================================

    description = (

        f"<b>{safe_text(invoice.plan_name)} "
        f"Subscription</b><br/>"

        f"{safe_text(invoice.billing_interval.capitalize())}"
        f" billing"
    )

    item_table = Table(
        [
            [
                Paragraph(
                    "DESCRIPTION",
                    styles["table_header"]
                ),

                Paragraph(
                    "AMOUNT",
                    styles["table_header_right"]
                )
            ],

            [
                Paragraph(
                    description,
                    styles["body"]
                ),

                Paragraph(
                    format_money(invoice.subtotal),
                    styles["right"]
                )
            ]
        ],

        colWidths=[
            content_width * 0.65,
            content_width * 0.35
        ],

        repeatRows=1
    )

    item_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("BACKGROUND", (0, 1), (-1, -1), BACKGROUND),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("LINEBELOW", (0, 1), (-1, 1), 0.7, BORDER)
        ])
    )

    elements.append(item_table)

    elements.append(Spacer(1, 20))


    # ======================================
    # FINANCIAL SUMMARY
    # ======================================

    summary_table = Table(
        [
            [
                Paragraph(
                    "Subtotal",
                    styles["body"]
                ),

                Paragraph(
                    format_money(invoice.subtotal),
                    styles["right"]
                )
            ],

            [
                Paragraph(
                    f"Tax ({invoice.tax_rate}%)",
                    styles["body"]
                ),

                Paragraph(
                    format_money(invoice.tax_amount),
                    styles["right"]
                )
            ],

            [
                Paragraph(
                    "TOTAL INVOICE AMOUNT",
                    styles["total_label"]
                ),

                Paragraph(
                    format_money(invoice.total_amount),
                    styles["total_amount"]
                )
            ]
        ],

        colWidths=[
            content_width * 0.58,
            content_width * 0.42
        ]
    )

    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 1), BACKGROUND),
            ("BACKGROUND", (0, 2), (-1, 2), LIGHT_PRIMARY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LINEABOVE", (0, 2), (-1, 2), 0.8, PRIMARY)
        ])
    )

    elements.append(
        KeepTogether([summary_table])
    )

    elements.append(Spacer(1, 24))


    # ======================================
    # PAYMENT STATUS AND NOTES
    # ======================================

    payment_notes = {

        "paid": (
            "This invoice has been paid."
        ),

        "unpaid": (
            "Payment is due by "
            f"{format_date(invoice.due_date)}."
        ),

        "draft": (
            "This invoice is a draft and "
            "has not been finalized."
        ),

        "void": (
            "This invoice has been voided "
            "and is not payable."
        )
    }

    elements.append(
        Paragraph(
            "PAYMENT INFORMATION",
            styles["label"]
        )
    )

    elements.append(
        Paragraph(
            payment_notes.get(
                status,
                "Please contact the billing administrator."
            ),
            styles["body"]
        )
    )

    elements.append(Spacer(1, 18))

    elements.append(
        Paragraph(
            "<b>Thank you for your business.</b>",
            styles["body"]
        )
    )

    elements.append(
        Paragraph(
            "This is a computer-generated billing document.",
            styles["note"]
        )
    )

    document.build(
        elements,
        onFirstPage=draw_footer,
        onLaterPages=draw_footer
    )

    buffer.seek(0)

    return buffer
