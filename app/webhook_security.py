"""
BillFlow - Subscription Billing Management

Webhook Cryptographic Security Module

Milestone 2 - Task 3
"""

import hashlib
import hmac
import json
import time

from app.config import settings


# ============================================================
# WEBHOOK HEADER CONFIGURATION
# ============================================================

WEBHOOK_SIGNATURE_HEADER = "X-BillFlow-Signature"

WEBHOOK_TIMESTAMP_HEADER = "X-BillFlow-Timestamp"

WEBHOOK_SIGNATURE_VERSION = "v1"


# ============================================================
# WEBHOOK TIMESTAMP GENERATION
# ============================================================

def generate_webhook_timestamp() -> int:

    return int(time.time())


# ============================================================
# WEBHOOK PAYLOAD SERIALIZATION
# ============================================================

def serialize_webhook_payload(
    payload: dict,
) -> bytes:

    if not isinstance(payload, dict):

        raise ValueError(
            "Webhook payload must be a dictionary"
        )

    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


# ============================================================
# WEBHOOK SIGNING MESSAGE
# ============================================================

def build_webhook_signing_message(
    payload: bytes,
    timestamp: int,
) -> bytes:

    if not isinstance(payload, bytes):

        raise ValueError(
            "Webhook payload must be bytes"
        )

    if not payload:

        raise ValueError(
            "Webhook payload cannot be empty"
        )

    if type(timestamp) is not int or timestamp <= 0:

        raise ValueError(
            "Webhook timestamp must be a positive integer"
        )

    timestamp_bytes = str(timestamp).encode(
        "ascii"
    )

    return timestamp_bytes + b"." + payload


# ============================================================
# WEBHOOK SECRET RETRIEVAL
# ============================================================

def get_webhook_signing_key() -> bytes:

    secret = (
        settings.PAYMENT_WEBHOOK_SECRET
        .get_secret_value()
    )

    return bytes.fromhex(secret)


# ============================================================
# HMAC-SHA256 SIGNATURE GENERATION
# ============================================================

def generate_webhook_signature(
    payload: bytes,
    timestamp: int,
) -> str:

    signing_message = (
        build_webhook_signing_message(
            payload=payload,
            timestamp=timestamp,
        )
    )

    signing_key = get_webhook_signing_key()

    signature = hmac.new(
        key=signing_key,

        msg=signing_message,

        digestmod=hashlib.sha256,
    ).hexdigest()

    return (
        f"{WEBHOOK_SIGNATURE_VERSION}"
        f"={signature}"
    )


# ============================================================
# SIGNED WEBHOOK HEADERS
# ============================================================

def create_signed_webhook_headers(
    payload: bytes,
    timestamp: int | None = None,
) -> dict[str, str]:

    if timestamp is None:

        timestamp = generate_webhook_timestamp()

    signature = generate_webhook_signature(
        payload=payload,
        timestamp=timestamp,
    )

    return {
        "Content-Type": "application/json",

        WEBHOOK_SIGNATURE_HEADER: signature,

        WEBHOOK_TIMESTAMP_HEADER: str(timestamp),
    }
# ============================================================
# WEBHOOK SECURITY EXCEPTION
# ============================================================

class WebhookSecurityError(Exception):

    """Raised when webhook authentication fails."""

    pass


# ============================================================
# WEBHOOK TIMESTAMP PARSING
# ============================================================

def parse_webhook_timestamp(
    timestamp_header: str | None,
) -> int:

    if not timestamp_header:

        raise WebhookSecurityError(
            "Missing webhook timestamp"
        )

    if not isinstance(timestamp_header, str):

        raise WebhookSecurityError(
            "Invalid webhook timestamp"
        )

    if (
        len(timestamp_header) > 12
        or not timestamp_header.isascii()
        or not timestamp_header.isdecimal()
    ):

        raise WebhookSecurityError(
            "Invalid webhook timestamp format"
        )

    timestamp = int(timestamp_header)

    if (
        timestamp <= 0
        or str(timestamp) != timestamp_header
    ):

        raise WebhookSecurityError(
            "Invalid webhook timestamp"
        )

    return timestamp


# ============================================================
# WEBHOOK TIMESTAMP VALIDATION
# ============================================================

def validate_webhook_timestamp(
    timestamp: int,
    current_timestamp: int | None = None,
) -> None:

    if type(timestamp) is not int or timestamp <= 0:

        raise WebhookSecurityError(
            "Invalid webhook timestamp"
        )

    if current_timestamp is None:

        current_timestamp = (
            generate_webhook_timestamp()
        )

    tolerance = (
        settings.PAYMENT_WEBHOOK_TOLERANCE_SECONDS
    )

    time_difference = (
        current_timestamp - timestamp
    )

    if time_difference > tolerance:

        raise WebhookSecurityError(
            "Webhook timestamp has expired"
        )

    if time_difference < -tolerance:

        raise WebhookSecurityError(
            "Webhook timestamp is too far in the future"
        )


# ============================================================
# WEBHOOK SIGNATURE FORMAT VALIDATION
# ============================================================

def validate_webhook_signature_format(
    signature_header: str | None,
) -> None:

    if not signature_header:

        raise WebhookSecurityError(
            "Missing webhook signature"
        )

    if not isinstance(signature_header, str):

        raise WebhookSecurityError(
            "Invalid webhook signature"
        )

    expected_prefix = (
        f"{WEBHOOK_SIGNATURE_VERSION}="
    )

    if not signature_header.startswith(
        expected_prefix
    ):

        raise WebhookSecurityError(
            "Unsupported webhook signature version"
        )

    signature_value = signature_header[
        len(expected_prefix):
    ]

    if len(signature_value) != 64:

        raise WebhookSecurityError(
            "Invalid webhook signature length"
        )

    if any(
        character not in "0123456789abcdef"
        for character in signature_value
    ):

        raise WebhookSecurityError(
            "Invalid webhook signature format"
        )


# ============================================================
# COMPLETE WEBHOOK SIGNATURE VERIFICATION
# ============================================================

def verify_webhook_signature(
    payload: bytes,
    signature_header: str | None,
    timestamp_header: str | None,
    *,
    current_timestamp: int | None = None,
) -> bool:

    # STEP 1: Validate raw payload.
    if not isinstance(payload, bytes):

        raise WebhookSecurityError(
            "Webhook payload must be bytes"
        )

    if not payload:

        raise WebhookSecurityError(
            "Webhook payload cannot be empty"
        )

    # STEP 2: Validate signature format.
    validate_webhook_signature_format(
        signature_header
    )

    # STEP 3: Parse timestamp.
    timestamp = parse_webhook_timestamp(
        timestamp_header
    )

    # STEP 4: Check timestamp validity.
    validate_webhook_timestamp(
        timestamp=timestamp,
        current_timestamp=current_timestamp,
    )

    # STEP 5: Recalculate expected signature.
    expected_signature = (
        generate_webhook_signature(
            payload=payload,
            timestamp=timestamp,
        )
    )

    # STEP 6: Compare signatures securely.
    if not hmac.compare_digest(
        expected_signature,
        signature_header,
    ):

        raise WebhookSecurityError(
            "Webhook signature verification failed"
        )

    return True