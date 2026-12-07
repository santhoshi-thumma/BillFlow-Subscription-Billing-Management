"""
BillFlow - Live Webhook API Verification

Milestone 2 - Task 3

Tests webhook authentication, payload validation,
and persistent duplicate event protection.
"""

import json

import httpx

from sqlalchemy import select

from app.config import settings

from app.database import SessionLocal

from app.models import Payment, WebhookEvent

from app.webhook_security import (
    WEBHOOK_SIGNATURE_HEADER,
    WEBHOOK_TIMESTAMP_HEADER,
    generate_webhook_timestamp,
    create_signed_webhook_headers,
    serialize_webhook_payload,
)


BASE_URL = "http://127.0.0.1:8000"

WEBHOOK_URL = f"{BASE_URL}/webhooks/payment"

REQUEST_ID = "BF-PAYMENT-DEMO-001"

PASSED = 0
FAILED = 0


# ============================================================
# LOAD EXISTING DEMONSTRATION EVENT
# ============================================================

def load_existing_event():

    with SessionLocal() as db:

        payment = db.scalar(
            select(Payment).where(
                Payment.request_id == REQUEST_ID
            )
        )

        if payment is None:

            raise RuntimeError(
                "Demonstration payment not found"
            )

        event = db.scalar(
            select(WebhookEvent)
            .where(
                WebhookEvent.payment_id == payment.id
            )
            .order_by(WebhookEvent.id)
            .limit(1)
        )

        if event is None:

            raise RuntimeError(
                "Demonstration webhook event not found"
            )

        if event.status != "processed":

            raise RuntimeError(
                "Demonstration webhook is not processed"
            )

        return dict(event.payload)


# ============================================================
# TEST RESULT REPORTING
# ============================================================

def check_result(
    name,
    response,
    expected_status,
    expected_fields=None,
):

    global PASSED, FAILED

    correct = (
        response.status_code == expected_status
    )

    if expected_fields:

        try:

            data = response.json()

            correct = correct and all(
                data.get(key) == value
                for key, value
                in expected_fields.items()
            )

        except ValueError:

            correct = False

    if correct:

        PASSED += 1

        print(
            f"[PASS] {name} "
            f"- HTTP {response.status_code}"
        )

    else:

        FAILED += 1

        print(
            f"[FAIL] {name} "
            f"- Expected {expected_status}, "
            f"received {response.status_code}"
        )

        print(
            "Response:",
            response.text,
        )


# ============================================================
# EXECUTE LIVE TESTS
# ============================================================

def main():

    payload_data = load_existing_event()

    payload = serialize_webhook_payload(
        payload_data
    )

    tolerance = (
        settings.PAYMENT_WEBHOOK_TOLERANCE_SECONDS
    )

    print("=" * 65)
    print("BILLFLOW LIVE WEBHOOK SECURITY TESTS")
    print("=" * 65)

    print(
        "Existing event:",
        payload_data["event_id"],
    )

    print(
        "Event type:",
        payload_data["event_type"],
    )

    print()

    with httpx.Client(timeout=15.0) as client:

        # TEST 1: Missing signature

        response = client.post(
            WEBHOOK_URL,
            content=payload,
            headers={
                "Content-Type": "application/json"
            },
        )

        check_result(
            "Missing signature",
            response,
            401,
        )

        # TEST 2: Invalid signature

        headers = create_signed_webhook_headers(
            payload,
            generate_webhook_timestamp(),
        )

        headers[WEBHOOK_SIGNATURE_HEADER] = (
            "v1=" + "0" * 64
        )

        response = client.post(
            WEBHOOK_URL,
            content=payload,
            headers=headers,
        )

        check_result(
            "Invalid signature",
            response,
            401,
        )

        # TEST 3: Expired timestamp

        expired_timestamp = (
            generate_webhook_timestamp()
            - tolerance
            - 60
        )

        headers = create_signed_webhook_headers(
            payload,
            expired_timestamp,
        )

        response = client.post(
            WEBHOOK_URL,
            content=payload,
            headers=headers,
        )

        check_result(
            "Expired timestamp",
            response,
            401,
        )

        # TEST 4: Future timestamp

        future_timestamp = (
            generate_webhook_timestamp()
            + tolerance
            + 60
        )

        headers = create_signed_webhook_headers(
            payload,
            future_timestamp,
        )

        response = client.post(
            WEBHOOK_URL,
            content=payload,
            headers=headers,
        )

        check_result(
            "Future timestamp",
            response,
            401,
        )

        # TEST 5: Tampered payload

        headers = create_signed_webhook_headers(
            payload,
            generate_webhook_timestamp(),
        )

        modified_data = dict(payload_data)

        modified_data["amount"] = "100.00"

        modified_payload = (
            serialize_webhook_payload(
                modified_data
            )
        )

        response = client.post(
            WEBHOOK_URL,
            content=modified_payload,
            headers=headers,
        )

        check_result(
            "Tampered payload",
            response,
            401,
        )

        # TEST 6: Unsupported content type

        response = client.post(
            WEBHOOK_URL,
            content=payload,
            headers={
                "Content-Type": "text/plain"
            },
        )

        check_result(
            "Unsupported content type",
            response,
            415,
        )

        # TEST 7: Oversized payload

        oversized_payload = b"x" * 65537

        response = client.post(
            WEBHOOK_URL,
            content=oversized_payload,
            headers={
                "Content-Type": "application/json"
            },
        )

        check_result(
            "Oversized payload",
            response,
            413,
        )

        # TEST 8: Signed invalid JSON

        invalid_json = b'{"event_id":'

        headers = create_signed_webhook_headers(
            invalid_json,
            generate_webhook_timestamp(),
        )

        response = client.post(
            WEBHOOK_URL,
            content=invalid_json,
            headers=headers,
        )

        check_result(
            "Signed invalid JSON",
            response,
            400,
        )

        # TEST 9: Signed invalid event schema

        invalid_event = b"{}"

        headers = create_signed_webhook_headers(
            invalid_event,
            generate_webhook_timestamp(),
        )

        response = client.post(
            WEBHOOK_URL,
            content=invalid_event,
            headers=headers,
        )

        check_result(
            "Signed invalid event",
            response,
            422,
        )

        # TEST 10: Valid signed duplicate event

        headers = create_signed_webhook_headers(
            payload,
            generate_webhook_timestamp(),
        )

        response = client.post(
            WEBHOOK_URL,
            content=payload,
            headers=headers,
        )

        check_result(
            "Valid signed duplicate event",
            response,
            200,
            {
                "duplicate_event": True,
                "status": "processed",
                "event_id": payload_data["event_id"],
            },
        )

        # TEST 11: Conflicting duplicate event

        conflicting_data = dict(payload_data)

        conflicting_data["amount"] = "100.00"

        conflicting_payload = (
            serialize_webhook_payload(
                conflicting_data
            )
        )

        headers = create_signed_webhook_headers(
            conflicting_payload,
            generate_webhook_timestamp(),
        )

        response = client.post(
            WEBHOOK_URL,
            content=conflicting_payload,
            headers=headers,
        )

        check_result(
            "Conflicting duplicate event",
            response,
            409,
        )

    print()
    print("=" * 65)
    print("TEST SUMMARY")
    print("=" * 65)

    print("Total tests:", PASSED + FAILED)
    print("Passed:", PASSED)
    print("Failed:", FAILED)

    if FAILED == 0:

        print(
            "ALL WEBHOOK API TESTS PASSED"
        )

    else:

        print(
            "WEBHOOK API VERIFICATION FAILED"
        )

    raise SystemExit(
        0 if FAILED == 0 else 1
    )


if __name__ == "__main__":

    main()