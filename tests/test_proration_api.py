"""
BillFlow Proration API Tests.

Tests proration preview endpoints, financial responses,
authentication, request validation and error handling.
"""

import unittest
from datetime import datetime, timezone
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user


class TestProrationPreviewAPI(unittest.TestCase):

    def setUp(self):

        self.db = MagicMock()

        self.user = SimpleNamespace(
            id=1,
            email="test@example.com",
            full_name="Test Administrator",
            is_active=True,
            role="admin",
        )

        self.previous_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.client = TestClient(app)

        self.url = "/subscriptions/5/proration-preview"

        self.preview = {
            "subscription_id": 5,
            "billing_cycle_id": 3,
            "invoice_id": 3,
            "old_plan_id": 2,
            "old_plan_name": "Professional Plus",
            "old_plan_price": Decimal("1199.00"),
            "new_plan_id": 5,
            "new_plan_name": "Business",
            "new_plan_price": Decimal("1799.00"),
            "billing_interval": "monthly",
            "cycle_start_date": date(2026, 12, 5),
            "cycle_end_date": date(2027, 1, 4),
            "renewal_date": date(2027, 1, 5),
            "effective_date": date(2026, 12, 6),
            "total_days": 31,
            "remaining_days": 30,
            "credit_amount": Decimal("1160.32"),
            "charge_amount": Decimal("1740.97"),
            "net_amount": Decimal("580.65"),
            "amount_due": Decimal("580.65"),
            "customer_credit": Decimal("0.00"),
            "adjustment_type": "upgrade",
            "currency": "INR",
        }

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )

    # ==========================================
    # SUCCESSFUL PRORATION PREVIEWS
    # ==========================================

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_upgrade_preview(self, mock_preview):

        mock_preview.return_value = self.preview

        response = self.client.post(
            self.url,
            json={"new_plan_id": 5},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["subscription_id"], 5)
        self.assertEqual(data["old_plan_id"], 2)
        self.assertEqual(data["new_plan_id"], 5)
        self.assertEqual(data["adjustment_type"], "upgrade")
        self.assertEqual(data["currency"], "INR")

        self.assertEqual(
            Decimal(str(data["amount_due"])),
            Decimal("580.65"),
        )

        self.assertEqual(
            Decimal(str(data["customer_credit"])),
            Decimal("0.00"),
        )

        mock_preview.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            new_plan_id=5,
        )

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_downgrade_preview(self, mock_preview):

        downgrade = self.preview.copy()

        downgrade.update({
            "old_plan_id": 5,
            "old_plan_name": "Business",
            "old_plan_price": Decimal("1799.00"),
            "new_plan_id": 2,
            "new_plan_name": "Professional Plus",
            "new_plan_price": Decimal("1199.00"),
            "credit_amount": Decimal("1740.97"),
            "charge_amount": Decimal("1160.32"),
            "net_amount": Decimal("-580.65"),
            "amount_due": Decimal("0.00"),
            "customer_credit": Decimal("580.65"),
            "adjustment_type": "downgrade",
        })

        mock_preview.return_value = downgrade

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["adjustment_type"], "downgrade"
        )

        self.assertEqual(
            Decimal(str(data["net_amount"])),
            Decimal("-580.65"),
        )

        self.assertEqual(
            Decimal(str(data["customer_credit"])),
            Decimal("580.65"),
        )

        self.assertEqual(
            Decimal(str(data["amount_due"])),
            Decimal("0.00"),
        )

        mock_preview.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            new_plan_id=2,
        )

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_preview_billing_cycle_details(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        response = self.client.post(
            self.url,
            json={"new_plan_id": 5},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["billing_cycle_id"], 3)
        self.assertEqual(data["invoice_id"], 3)
        self.assertEqual(data["total_days"], 31)
        self.assertEqual(data["remaining_days"], 30)
        self.assertEqual(data["billing_interval"], "monthly")

        self.assertEqual(
            data["renewal_date"], "2027-01-05"
        )

        self.assertEqual(
            data["effective_date"], "2026-12-06"
        )

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_preview_does_not_write_at_router(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        response = self.client.post(
            self.url,
            json={"new_plan_id": 5},
        )

        self.assertEqual(response.status_code, 200)

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.flush.assert_not_called()
        self.db.delete.assert_not_called()

    # ==========================================
    # RESOURCE NOT FOUND
    # ==========================================

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_subscription_not_found(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

        response = self.client.post(
            "/subscriptions/99999/proration-preview",
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 404)

        self.assertEqual(
            response.json()["detail"],
            "Subscription not found",
        )

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_selected_plan_not_found(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=404,
            detail="Selected plan not found",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 99999},
        )

        self.assertEqual(response.status_code, 404)

        self.assertEqual(
            response.json()["detail"],
            "Selected plan not found",
        )

    # ==========================================
    # BUSINESS RULE CONFLICTS
    # ==========================================

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_same_plan_rejected(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=409,
            detail="Subscription already uses the selected plan",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 5},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_archived_plan_rejected(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=409,
            detail="Cannot change to an archived plan",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 3},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_different_billing_interval(
        self, mock_preview
    ):

        mock_preview.side_effect = HTTPException(
            status_code=409,
            detail=(
                "Mid-cycle plan changes require "
                "the same billing interval"
            ),
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 6},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_missing_billing_cycle(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=409,
            detail="No current billing cycle found",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_missing_invoice(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=409,
            detail=(
                "Generate an invoice for the current "
                "billing cycle before changing plans"
            ),
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_inactive_subscription(self, mock_preview):

        mock_preview.side_effect = HTTPException(
            status_code=409,
            detail="Only active subscriptions support proration",
        )

        response = self.client.post(
            "/subscriptions/1/proration-preview",
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # REQUEST VALIDATION
    # ==========================================

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_zero_plan_id(self, mock_preview):

        response = self.client.post(
            self.url,
            json={"new_plan_id": 0},
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_negative_plan_id(self, mock_preview):

        response = self.client.post(
            self.url,
            json={"new_plan_id": -1},
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_invalid_plan_id_type(self, mock_preview):

        response = self.client.post(
            self.url,
            json={"new_plan_id": "invalid"},
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_missing_plan_id(self, mock_preview):

        response = self.client.post(
            self.url,
            json={},
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_invalid_subscription_id(self, mock_preview):

        response = self.client.post(
            "/subscriptions/0/proration-preview",
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_negative_subscription_id(self, mock_preview):

        response = self.client.post(
            "/subscriptions/-1/proration-preview",
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_unexpected_request_field(self, mock_preview):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "custom_price": "1.00",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_preview.assert_not_called()

    # ==========================================
    # AUTHENTICATION SECURITY
    # ==========================================

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_unauthorized_preview(self, mock_preview):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 401)
        mock_preview.assert_not_called()

    @patch(
        "app.routers.subscriptions.preview_plan_change"
    )
    def test_invalid_authentication_token(
        self, mock_preview
    ):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)
        mock_preview.assert_not_called()
class TestPlanChangeAPI(unittest.TestCase):
    """Tests for the BillFlow plan change endpoint."""

    def setUp(self):

        self.db = MagicMock()

        self.user = SimpleNamespace(
            id=1,
            email="test@example.com",
            full_name="Test Administrator",
            is_active=True,
            role="admin",
        )

        self.previous_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.client = TestClient(app)

        self.url = "/subscriptions/5/change-plan"

        self.subscription = {
            "id": 5,
            "customer_id": 1,
            "plan_id": 5,
            "status": "active",
            "start_date": date(2026, 12, 5),
            "end_date": None,
            "trial_end_date": None,
            "status_changed_at": datetime.now(timezone.utc),
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )

    # ==========================================
    # SUCCESSFUL PLAN CHANGES
    # ==========================================

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_successful_upgrade(self, mock_change):

        mock_change.return_value = self.subscription

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "request_id": "test-upgrade-001",
            },
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["id"], 5)
        self.assertEqual(data["plan_id"], 5)
        self.assertEqual(data["status"], "active")

        mock_change.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            new_plan_id=5,
            performed_by="test@example.com",
            request_id="test-upgrade-001",
            expected_old_plan_id=None,
            expected_net_amount=None,
            expected_effective_date=None,
        )

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_successful_downgrade(self, mock_change):

        subscription = self.subscription.copy()
        subscription["plan_id"] = 2

        mock_change.return_value = subscription

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "request_id": "test-downgrade-001",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["plan_id"], 2)
        self.assertEqual(response.json()["status"], "active")

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_plan_change_without_request_id(
        self, mock_change
    ):

        mock_change.return_value = self.subscription

        response = self.client.post(
            self.url,
            json={"new_plan_id": 5},
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsNone(
            mock_change.call_args.kwargs["request_id"]
        )

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_legacy_plan_id_field(self, mock_change):

        mock_change.return_value = self.subscription

        response = self.client.post(
            self.url,
            json={"plan_id": 5},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_change.call_args.kwargs["new_plan_id"],
            5,
        )

    # ==========================================
    # PREVIEW CONFIRMATION PROTECTION
    # ==========================================

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_confirm_upgrade_with_preview(
        self, mock_change
    ):

        mock_change.return_value = self.subscription

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "request_id": "test-confirm-upgrade-001",
                "expected_old_plan_id": 2,
                "expected_net_amount": "580.65",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 200)

        mock_change.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            new_plan_id=5,
            performed_by="test@example.com",
            request_id="test-confirm-upgrade-001",
            expected_old_plan_id=2,
            expected_net_amount=Decimal("580.65"),
            expected_effective_date=date(2026, 12, 6),
        )

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_confirm_downgrade_with_preview(
        self, mock_change
    ):

        subscription = self.subscription.copy()
        subscription["plan_id"] = 2

        mock_change.return_value = subscription

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "request_id": "test-confirm-downgrade-001",
                "expected_old_plan_id": 5,
                "expected_net_amount": "-580.65",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_change.call_args.kwargs[
                "expected_net_amount"
            ],
            Decimal("-580.65"),
        )

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_stale_preview_rejected(self, mock_change):

        mock_change.side_effect = HTTPException(
            status_code=409,
            detail="Proration preview has changed",
        )

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 5,
                "request_id": "test-stale-preview-001",
                "expected_old_plan_id": 2,
                "expected_net_amount": "500.00",
                "expected_effective_date": "2026-12-06",
            },
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # BUSINESS RULE ERROR HANDLING
    # ==========================================

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_subscription_not_found(self, mock_change):

        mock_change.side_effect = HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

        response = self.client.post(
            "/subscriptions/99999/change-plan",
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 404)

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_plan_not_found(self, mock_change):

        mock_change.side_effect = HTTPException(
            status_code=404,
            detail="Selected plan not found",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 99999},
        )

        self.assertEqual(response.status_code, 404)

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_archived_plan_rejected(self, mock_change):

        mock_change.side_effect = HTTPException(
            status_code=409,
            detail="Cannot change to an archived plan",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 3},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_same_plan_rejected(self, mock_change):

        mock_change.side_effect = HTTPException(
            status_code=409,
            detail="Subscription already uses the selected plan",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 5},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_cancelled_subscription_rejected(
        self, mock_change
    ):

        mock_change.side_effect = HTTPException(
            status_code=409,
            detail="Subscription cannot change plans",
        )

        response = self.client.post(
            "/subscriptions/1/change-plan",
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 409)

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_different_billing_interval(
        self, mock_change
    ):

        mock_change.side_effect = HTTPException(
            status_code=409,
            detail="Billing interval mismatch",
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 6},
        )

        self.assertEqual(response.status_code, 409)

    # ==========================================
    # REQUEST VALIDATION
    # ==========================================

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_zero_plan_id(self, mock_change):

        response = self.client.post(
            self.url,
            json={"new_plan_id": 0},
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_negative_plan_id(self, mock_change):

        response = self.client.post(
            self.url,
            json={"new_plan_id": -5},
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_missing_plan_id(self, mock_change):

        response = self.client.post(
            self.url,
            json={},
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_short_request_id(self, mock_change):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "request_id": "abc",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_long_request_id(self, mock_change):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "request_id": "a" * 65,
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_invalid_request_id_characters(
        self, mock_change
    ):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "request_id": "invalid request @123",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_invalid_effective_date(self, mock_change):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "expected_effective_date": "invalid-date",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_unexpected_request_field(self, mock_change):

        response = self.client.post(
            self.url,
            json={
                "new_plan_id": 2,
                "custom_price": "1.00",
            },
        )

        self.assertEqual(response.status_code, 422)
        mock_change.assert_not_called()

    # ==========================================
    # AUTHENTICATION SECURITY
    # ==========================================

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_unauthorized_plan_change(self, mock_change):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
        )

        self.assertEqual(response.status_code, 401)
        mock_change.assert_not_called()

    @patch(
        "app.routers.subscriptions.execute_plan_change"
    )
    def test_invalid_authentication_token(
        self, mock_change
    ):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.post(
            self.url,
            json={"new_plan_id": 2},
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)
        mock_change.assert_not_called()
class TestPlanChangeHistoryAPI(unittest.TestCase):
    """Tests for BillFlow plan change history endpoints."""

    def setUp(self):

        self.db = MagicMock()

        self.user = SimpleNamespace(
            id=1,
            email="test@example.com",
            full_name="Test Administrator",
            is_active=True,
            role="admin",
        )

        self.previous_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.client = TestClient(app)

        self.url = "/subscriptions/5/plan-changes"

        self.adjustment = {
            "id": 4,
            "subscription_id": 5,
            "billing_cycle_id": 3,
            "invoice_id": 3,
            "old_plan_id": 2,
            "new_plan_id": 5,
            "old_plan_name": "Professional Plus",
            "new_plan_name": "Business",
            "old_plan_price": Decimal("1199.00"),
            "new_plan_price": Decimal("1799.00"),
            "total_days": 31,
            "remaining_days": 30,
            "credit_amount": Decimal("1160.32"),
            "charge_amount": Decimal("1740.97"),
            "net_amount": Decimal("580.65"),
            "adjustment_type": "upgrade",
            "request_id": "test-history-upgrade-001",
            "effective_date": date(2026, 12, 6),
            "performed_by": "test@example.com",
            "created_at": datetime(
                2026, 12, 6, 10, 0,
                tzinfo=timezone.utc,
            ),
        }

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.previous_overrides
        )

    # ==========================================
    # SUCCESSFUL HISTORY RETRIEVAL
    # ==========================================

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_get_plan_change_history(self, mock_history):

        mock_history.return_value = [self.adjustment]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id"], 4)
        self.assertEqual(data[0]["subscription_id"], 5)

        mock_history.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            skip=0,
            limit=50,
        )

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_empty_plan_change_history(self, mock_history):

        mock_history.return_value = []

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_upgrade_history_details(self, mock_history):

        mock_history.return_value = [self.adjustment]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()[0]

        self.assertEqual(
            data["old_plan_name"], "Professional Plus"
        )

        self.assertEqual(
            data["new_plan_name"], "Business"
        )

        self.assertEqual(
            data["adjustment_type"], "upgrade"
        )

        self.assertEqual(
            Decimal(str(data["net_amount"])),
            Decimal("580.65"),
        )

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_downgrade_history_details(self, mock_history):

        downgrade = self.adjustment.copy()

        downgrade.update({
            "id": 3,
            "old_plan_id": 5,
            "new_plan_id": 2,
            "old_plan_name": "Business",
            "new_plan_name": "Professional Plus",
            "old_plan_price": Decimal("1799.00"),
            "new_plan_price": Decimal("1199.00"),
            "credit_amount": Decimal("1740.97"),
            "charge_amount": Decimal("1160.32"),
            "net_amount": Decimal("-580.65"),
            "adjustment_type": "downgrade",
            "request_id": "test-history-downgrade-001",
        })

        mock_history.return_value = [downgrade]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()[0]

        self.assertEqual(
            data["adjustment_type"], "downgrade"
        )

        self.assertEqual(
            Decimal(str(data["net_amount"])),
            Decimal("-580.65"),
        )

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_multiple_history_records(self, mock_history):

        previous = self.adjustment.copy()

        previous.update({
            "id": 2,
            "request_id": "test-history-previous-001",
            "effective_date": date(2026, 12, 5),
            "remaining_days": 31,
            "credit_amount": Decimal("1199.00"),
            "charge_amount": Decimal("1799.00"),
            "net_amount": Decimal("600.00"),
            "created_at": datetime(
                2026, 12, 5, 10, 0,
                tzinfo=timezone.utc,
            ),
        })

        mock_history.return_value = [
            self.adjustment,
            previous,
        ]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["id"], 4)
        self.assertEqual(data[1]["id"], 2)

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_history_financial_details(self, mock_history):

        mock_history.return_value = [self.adjustment]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()[0]

        credit = Decimal(str(data["credit_amount"]))
        charge = Decimal(str(data["charge_amount"]))
        net = Decimal(str(data["net_amount"]))

        self.assertEqual(credit, Decimal("1160.32"))
        self.assertEqual(charge, Decimal("1740.97"))
        self.assertEqual(net, charge - credit)

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_history_audit_details(self, mock_history):

        mock_history.return_value = [self.adjustment]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()[0]

        self.assertEqual(
            data["performed_by"], "test@example.com"
        )

        self.assertEqual(
            data["request_id"], "test-history-upgrade-001"
        )

        self.assertEqual(
            data["effective_date"], "2026-12-06"
        )

        self.assertIn("created_at", data)

    # ==========================================
    # PAGINATION
    # ==========================================

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_history_pagination(self, mock_history):

        mock_history.return_value = [self.adjustment]

        response = self.client.get(
            self.url,
            params={
                "skip": 2,
                "limit": 10,
            },
        )

        self.assertEqual(response.status_code, 200)

        mock_history.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            skip=2,
            limit=10,
        )

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_maximum_pagination_limit(self, mock_history):

        mock_history.return_value = []

        response = self.client.get(
            self.url,
            params={"limit": 100},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            mock_history.call_args.kwargs["limit"],
            100,
        )

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_invalid_pagination_limit(self, mock_history):

        response = self.client.get(
            self.url,
            params={"limit": 101},
        )

        self.assertEqual(response.status_code, 422)
        mock_history.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_zero_pagination_limit(self, mock_history):

        response = self.client.get(
            self.url,
            params={"limit": 0},
        )

        self.assertEqual(response.status_code, 422)
        mock_history.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_negative_pagination_offset(self, mock_history):

        response = self.client.get(
            self.url,
            params={"skip": -1},
        )

        self.assertEqual(response.status_code, 422)
        mock_history.assert_not_called()

    # ==========================================
    # RESOURCE AND REQUEST VALIDATION
    # ==========================================

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_subscription_not_found(self, mock_history):

        mock_history.side_effect = HTTPException(
            status_code=404,
            detail="Subscription not found",
        )

        response = self.client.get(
            "/subscriptions/99999/plan-changes"
        )

        self.assertEqual(response.status_code, 404)

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_zero_subscription_id(self, mock_history):

        response = self.client.get(
            "/subscriptions/0/plan-changes"
        )

        self.assertEqual(response.status_code, 422)
        mock_history.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_negative_subscription_id(self, mock_history):

        response = self.client.get(
            "/subscriptions/-1/plan-changes"
        )

        self.assertEqual(response.status_code, 422)
        mock_history.assert_not_called()

    # ==========================================
    # AUTHENTICATION AND READ-ONLY BEHAVIOUR
    # ==========================================

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_unauthorized_history(self, mock_history):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 401)
        mock_history.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_invalid_authentication_token(
        self, mock_history
    ):

        app.dependency_overrides.pop(
            get_current_user,
            None,
        )

        response = self.client.get(
            self.url,
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)
        mock_history.assert_not_called()

    @patch(
        "app.routers.subscriptions.get_plan_change_history"
    )
    def test_history_router_is_read_only(self, mock_history):

        mock_history.return_value = [self.adjustment]

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.flush.assert_not_called()
        self.db.delete.assert_not_called()
if __name__ == "__main__":
    unittest.main()