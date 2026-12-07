"""
BillFlow - Subscription Billing Management

Secure Payment Webhook REST API

Milestone 2 - Task 3
"""

import json

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)

from pydantic import ValidationError

from sqlalchemy.orm import Session

from starlette.concurrency import run_in_threadpool

from app.database import get_db

from app.schemas import (
    WebhookEventRequest,
    WebhookProcessingResponse,
)

from app.webhook_security import (
    WEBHOOK_SIGNATURE_HEADER,
    WEBHOOK_TIMESTAMP_HEADER,
    WebhookSecurityError,
    verify_webhook_signature,
)

from app.services.webhook_service import (
    process_payment_webhook,
)


# ============================================================
# WEBHOOK ROUTER CONFIGURATION
# ============================================================

router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"],
)


MAX_WEBHOOK_BODY_SIZE = 64 * 1024


# ============================================================
# REQUEST CONTENT TYPE VALIDATION
# ============================================================

def validate_webhook_content_type(
    request: Request,
) -> None:

    content_type = (
        request.headers.get(
            "content-type",
            "",
        )
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if content_type != "application/json":

        raise HTTPException(
            status_code=415,
            detail=(
                "Webhook content type must "
                "be application/json"
            ),
        )


# ============================================================
# REQUEST SIZE PROTECTION
# ============================================================

async def read_webhook_body(
    request: Request,
) -> bytes:

    content_length = request.headers.get(
        "content-length"
    )

    if content_length is not None:

        if (
            not content_length.isascii()
            or not content_length.isdecimal()
            or len(content_length) > 20
        ):

            raise HTTPException(
                status_code=400,
                detail="Invalid Content-Length",
            )

        declared_size = int(content_length)

        if declared_size > MAX_WEBHOOK_BODY_SIZE:

            raise HTTPException(
                status_code=413,
                detail="Webhook payload too large",
            )

    body = bytearray()

    async for chunk in request.stream():

        if (
            len(body) + len(chunk)
            > MAX_WEBHOOK_BODY_SIZE
        ):

            raise HTTPException(
                status_code=413,
                detail="Webhook payload too large",
            )

        body.extend(chunk)

    return bytes(body)


# ============================================================
# WEBHOOK AUTHENTICATION
# ============================================================

def authenticate_webhook(
    request: Request,
    payload: bytes,
) -> None:

    signatures = request.headers.getlist(
        WEBHOOK_SIGNATURE_HEADER
    )

    timestamps = request.headers.getlist(
        WEBHOOK_TIMESTAMP_HEADER
    )

    if (
        len(signatures) != 1
        or len(timestamps) != 1
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid webhook authentication",
        )

    try:

        verify_webhook_signature(
            payload=payload,
            signature_header=signatures[0],
            timestamp_header=timestamps[0],
        )

    except WebhookSecurityError:

        raise HTTPException(
            status_code=401,
            detail="Invalid webhook authentication",
        ) from None


# ============================================================
# STRICT JSON HELPERS
# ============================================================

def reject_duplicate_json_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise ValueError(
                "Duplicate JSON key"
            )

        result[key] = value

    return result


def reject_invalid_json_constant(value):

    raise ValueError(
        "Invalid JSON constant"
    )


# ============================================================
# WEBHOOK PAYLOAD VALIDATION
# ============================================================

def parse_webhook_payload(
    payload: bytes,
) -> WebhookEventRequest:

    try:

        data = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=(
                reject_duplicate_json_keys
            ),
            parse_constant=(
                reject_invalid_json_constant
            ),
        )

    except (
        UnicodeDecodeError,
        ValueError,
        RecursionError,
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid webhook JSON payload",
        ) from None

    try:

        return WebhookEventRequest.model_validate(
            data
        )

    except ValidationError:

        raise HTTPException(
            status_code=422,
            detail="Invalid webhook event details",
        ) from None


# ============================================================
# SECURE PAYMENT WEBHOOK ENDPOINT
# ============================================================

@router.post(
    "/payment",
    response_model=WebhookProcessingResponse,
    status_code=status.HTTP_200_OK,
    summary="Receive authenticated payment webhook",
    description=(
        "Receives signed mock payment gateway events. "
        "Validates HMAC-SHA256 signatures, timestamps, "
        "request size and event details before "
        "transactional database processing."
    ),
    responses={
        400: {
            "description": "Invalid JSON payload"
        },
        401: {
            "description": "Invalid webhook authentication"
        },
        404: {
            "description": "Payment or invoice not found"
        },
        409: {
            "description": "Webhook event conflict"
        },
        413: {
            "description": "Webhook payload too large"
        },
        415: {
            "description": "Unsupported content type"
        },
        422: {
            "description": "Invalid webhook event details"
        },
    },
)
async def receive_payment_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> WebhookProcessingResponse:

    # STEP 1: Validate content type.

    validate_webhook_content_type(
        request
    )

    # STEP 2: Read size-limited raw payload.

    payload = await read_webhook_body(
        request
    )

    # STEP 3: Authenticate exact raw payload.

    authenticate_webhook(
        request=request,
        payload=payload,
    )

    # STEP 4: Validate authenticated event.

    event = parse_webhook_payload(
        payload
    )

    # STEP 5: Execute synchronous database service
    # in a worker thread.

    return await run_in_threadpool(
        process_payment_webhook,
        db=db,
        event=event,
    )