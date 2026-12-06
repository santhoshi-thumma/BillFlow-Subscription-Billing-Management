import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.proration_service import execute_plan_change
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from sqlalchemy.exc import IntegrityError

from app.models import ProrationAdjustment, AuditLog
from app.schemas import ProrationAdjustmentType

class TestPlanChangeService(unittest.TestCase):
    """Tests for subscription plan change validation."""

    def setUp(self):
        self.db = MagicMock(spec=Session)

        self.subscription = MagicMock()
        self.subscription.id = 5
        self.subscription.customer_id = 1
        self.subscription.plan_id = 5
        self.subscription.status = "active"

        self.performed_by = "tester@billflow.local"

    def test_subscription_not_found(self):
        self.db.scalar.return_value = None

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=99999,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-missing-subscription",
            )

        self.assertEqual(
            context.exception.status_code, 404
        )

        self.db.rollback.assert_called_once()
        self.db.commit.assert_not_called()

    def test_cancelled_subscription_rejected(self):
        self.subscription.status = "cancelled"

        self.db.scalar.side_effect = [
            self.subscription,
            None,
        ]

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-cancelled-subscription",
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.rollback.assert_called_once()
        self.db.commit.assert_not_called()

    def test_paused_subscription_rejected(self):
        self.subscription.status = "paused"

        self.db.scalar.side_effect = [
            self.subscription,
            None,
        ]

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-paused-subscription",
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.commit.assert_not_called()

    def test_past_due_subscription_rejected(self):
        self.subscription.status = "past_due"

        self.db.scalar.side_effect = [
            self.subscription,
            None,
        ]

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-past-due-subscription",
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.commit.assert_not_called()

    def test_duplicate_request_returns_subscription(self):
        adjustment = MagicMock()
        adjustment.subscription_id = 5
        adjustment.new_plan_id = 5
        adjustment.performed_by = self.performed_by

        self.db.scalar.side_effect = [
            self.subscription,
            adjustment,
        ]

        result = execute_plan_change(
            db=self.db,
            subscription_id=5,
            new_plan_id=5,
            performed_by=self.performed_by,
            request_id="test-existing-request",
        )

        self.assertIs(result, self.subscription)
        self.db.add.assert_not_called()
        self.db.flush.assert_not_called()

    def test_request_id_conflict_different_plan(self):
        adjustment = MagicMock()
        adjustment.subscription_id = 5
        adjustment.new_plan_id = 2
        adjustment.performed_by = self.performed_by

        self.db.scalar.side_effect = [
            self.subscription,
            adjustment,
        ]

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=1,
                performed_by=self.performed_by,
                request_id="test-conflicting-plan",
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()

    def test_request_id_conflict_different_subscription(self):
        adjustment = MagicMock()
        adjustment.subscription_id = 6
        adjustment.new_plan_id = 2
        adjustment.performed_by = self.performed_by

        self.db.scalar.side_effect = [
            self.subscription,
            adjustment,
        ]

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-conflicting-subscription",
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.add.assert_not_called()

    def test_request_id_conflict_different_user(self):
        adjustment = MagicMock()
        adjustment.subscription_id = 5
        adjustment.new_plan_id = 2
        adjustment.performed_by = "another@billflow.local"

        self.db.scalar.side_effect = [
            self.subscription,
            adjustment,
        ]

        with self.assertRaises(HTTPException) as context:
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-conflicting-user",
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.add.assert_not_called()

    @patch(
        "app.services.proration_service.change_subscription_plan"
    )
    def test_trial_plan_change(self, mock_change_plan):
        self.subscription.status = "trial"

        self.db.scalar.side_effect = [
            self.subscription,
            None,
        ]

        mock_change_plan.return_value = self.subscription

        result = execute_plan_change(
            db=self.db,
            subscription_id=5,
            new_plan_id=2,
            performed_by=self.performed_by,
            request_id="test-trial-plan-change",
        )

        self.assertIs(result, self.subscription)

        mock_change_plan.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            new_plan_id=2,
            performed_by=self.performed_by,
        )

    def test_database_error_triggers_rollback(self):
        self.db.scalar.side_effect = RuntimeError(
            "Simulated database failure"
        )

        with self.assertRaises(RuntimeError):
            execute_plan_change(
                db=self.db,
                subscription_id=5,
                new_plan_id=2,
                performed_by=self.performed_by,
                request_id="test-database-failure",
            )

        self.db.rollback.assert_called_once()
        self.db.commit.assert_not_called()
class TestPlanChangeTransactions(unittest.TestCase):
    """Tests for BillFlow financial transaction protection."""

    def setUp(self):

        self.db = MagicMock(spec=Session)

        self.subscription = SimpleNamespace(
            id=5,
            customer_id=1,
            plan_id=2,
            status="active",
        )

        self.performed_by = "tester@billflow.local"

        self.request_id = "test-transaction-001"

        self.preview = SimpleNamespace(
            subscription_id=5,
            billing_cycle_id=3,
            invoice_id=3,

            old_plan_id=2,
            old_plan_name="Professional Plus",
            old_plan_price=Decimal("1199.00"),

            new_plan_id=5,
            new_plan_name="Business",
            new_plan_price=Decimal("1799.00"),

            total_days=31,
            remaining_days=30,

            credit_amount=Decimal("1160.32"),
            charge_amount=Decimal("1740.97"),
            net_amount=Decimal("580.65"),

            amount_due=Decimal("580.65"),
            customer_credit=Decimal("0.00"),

            adjustment_type=(
                ProrationAdjustmentType.UPGRADE
            ),

            effective_date=date(2026, 12, 6),
        )

        self.db.scalar.side_effect = [
            self.subscription,
            None,
        ]

        self.db.flush.side_effect = (
            self.assign_adjustment_id
        )

    def assign_adjustment_id(self):
        """Simulate PostgreSQL assigning an adjustment ID."""

        adjustment = self.db.add.call_args_list[0].args[0]
        adjustment.id = 101

    def execute_change(self, **overrides):

        parameters = {
            "db": self.db,
            "subscription_id": 5,
            "new_plan_id": 5,
            "performed_by": self.performed_by,
            "request_id": self.request_id,
        }

        parameters.update(overrides)

        return execute_plan_change(**parameters)

    # ==========================================
    # SUCCESSFUL FINANCIAL TRANSACTIONS
    # ==========================================

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_successful_upgrade_transaction(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        result = self.execute_change()

        self.assertIs(result, self.subscription)
        self.assertEqual(result.plan_id, 5)

        self.assertEqual(self.db.add.call_count, 2)

        adjustment = (
            self.db.add.call_args_list[0].args[0]
        )

        self.assertIsInstance(
            adjustment, ProrationAdjustment
        )

        self.assertEqual(adjustment.subscription_id, 5)
        self.assertEqual(adjustment.old_plan_id, 2)
        self.assertEqual(adjustment.new_plan_id, 5)

        self.assertEqual(
            adjustment.net_amount,
            Decimal("580.65"),
        )

        self.assertEqual(
            adjustment.adjustment_type,
            "upgrade",
        )

        self.db.flush.assert_called_once()
        self.db.commit.assert_called_once()
        self.db.refresh.assert_called_once_with(
            self.subscription
        )

        self.db.rollback.assert_not_called()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_successful_downgrade_transaction(
        self, mock_preview
    ):

        self.subscription.plan_id = 5

        self.preview.old_plan_id = 5
        self.preview.old_plan_name = "Business"
        self.preview.old_plan_price = Decimal("1799.00")

        self.preview.new_plan_id = 2
        self.preview.new_plan_name = "Professional Plus"
        self.preview.new_plan_price = Decimal("1199.00")

        self.preview.credit_amount = Decimal("1740.97")
        self.preview.charge_amount = Decimal("1160.32")
        self.preview.net_amount = Decimal("-580.65")

        self.preview.amount_due = Decimal("0.00")
        self.preview.customer_credit = Decimal("580.65")

        self.preview.adjustment_type = (
            ProrationAdjustmentType.DOWNGRADE
        )

        mock_preview.return_value = self.preview

        result = self.execute_change(new_plan_id=2)

        self.assertEqual(result.plan_id, 2)

        adjustment = (
            self.db.add.call_args_list[0].args[0]
        )

        self.assertEqual(
            adjustment.net_amount,
            Decimal("-580.65"),
        )

        self.assertEqual(
            adjustment.adjustment_type,
            "downgrade",
        )

        audit = self.db.add.call_args_list[1].args[0]

        self.assertEqual(
            audit.new_value["customer_credit"],
            "580.65",
        )

        self.db.commit.assert_called_once()
        self.db.rollback.assert_not_called()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_audit_log_created_with_adjustment(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        self.execute_change()

        audit = self.db.add.call_args_list[1].args[0]

        self.assertIsInstance(audit, AuditLog)

        self.assertEqual(
            audit.entity_type, "subscription"
        )

        self.assertEqual(audit.entity_id, 5)
        self.assertEqual(audit.action, "plan_changed")

        self.assertEqual(
            audit.old_value["plan_id"], 2
        )

        self.assertEqual(
            audit.new_value["plan_id"], 5
        )

        self.assertEqual(
            audit.new_value["proration_adjustment_id"],
            101,
        )

        self.assertEqual(
            audit.new_value["net_amount"],
            "580.65",
        )

        self.assertEqual(
            audit.performed_by,
            self.performed_by,
        )

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_preview_uses_record_locking(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        self.execute_change()

        mock_preview.assert_called_once_with(
            db=self.db,
            subscription_id=5,
            new_plan_id=5,
            lock_records=True,
        )

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_original_invoice_reference_preserved(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        self.execute_change()

        adjustment = (
            self.db.add.call_args_list[0].args[0]
        )

        audit = self.db.add.call_args_list[1].args[0]

        self.assertEqual(adjustment.invoice_id, 3)

        self.assertEqual(
            audit.new_value["invoice_id"], 3
        )

        self.assertEqual(
            adjustment.billing_cycle_id, 3
        )

        self.db.delete.assert_not_called()

    # ==========================================
    # DUPLICATE REQUEST PROTECTION
    # ==========================================

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_duplicate_request_skips_proration(
        self, mock_preview
    ):

        existing_adjustment = SimpleNamespace(
            subscription_id=5,
            new_plan_id=5,
            performed_by=self.performed_by,
        )

        self.subscription.plan_id = 5

        self.db.scalar.side_effect = [
            self.subscription,
            existing_adjustment,
        ]

        result = self.execute_change()

        self.assertIs(result, self.subscription)

        mock_preview.assert_not_called()

        self.db.add.assert_not_called()
        self.db.flush.assert_not_called()
        self.db.commit.assert_called_once()

    # ==========================================
    # PREVIEW CONFIRMATION PROTECTION
    # ==========================================

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_matching_preview_accepted(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        result = self.execute_change(
            expected_old_plan_id=2,
            expected_net_amount=Decimal("580.65"),
            expected_effective_date=date(2026, 12, 6),
        )

        self.assertEqual(result.plan_id, 5)
        self.db.commit.assert_called_once()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_stale_preview_amount_rejected(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        with self.assertRaises(HTTPException) as context:

            self.execute_change(
                expected_old_plan_id=2,
                expected_net_amount=Decimal("500.00"),
                expected_effective_date=date(2026, 12, 6),
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.assertEqual(self.subscription.plan_id, 2)

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.rollback.assert_called_once()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_stale_preview_date_rejected(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        with self.assertRaises(HTTPException) as context:

            self.execute_change(
                expected_old_plan_id=2,
                expected_net_amount=Decimal("580.65"),
                expected_effective_date=date(2026, 12, 5),
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.rollback.assert_called_once()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_changed_original_plan_rejected(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        with self.assertRaises(HTTPException) as context:

            self.execute_change(
                expected_old_plan_id=1,
                expected_net_amount=Decimal("580.65"),
                expected_effective_date=date(2026, 12, 6),
            )

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.db.add.assert_not_called()
        self.db.commit.assert_not_called()
        self.db.rollback.assert_called_once()

    # ==========================================
    # DATABASE FAILURE AND ROLLBACK
    # ==========================================

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_integrity_error_triggers_rollback(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        self.db.flush.side_effect = IntegrityError(
            "INSERT INTO proration_adjustments",
            {},
            Exception("Simulated duplicate request ID"),
        )

        with self.assertRaises(HTTPException) as context:

            self.execute_change()

        self.assertEqual(
            context.exception.status_code, 409
        )

        self.assertEqual(self.subscription.plan_id, 2)

        self.db.rollback.assert_called_once()
        self.db.commit.assert_not_called()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_audit_failure_triggers_rollback(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        self.db.add.side_effect = [
            None,
            RuntimeError("Simulated audit logging failure"),
        ]

        with self.assertRaises(RuntimeError):

            self.execute_change()

        self.db.rollback.assert_called_once()
        self.db.commit.assert_not_called()

    @patch(
        "app.services.proration_service.preview_plan_change"
    )
    def test_commit_failure_triggers_rollback(
        self, mock_preview
    ):

        mock_preview.return_value = self.preview

        self.db.commit.side_effect = RuntimeError(
            "Simulated transaction commit failure"
        )

        with self.assertRaises(RuntimeError):

            self.execute_change()

        self.db.commit.assert_called_once()
        self.db.rollback.assert_called_once()
        self.db.refresh.assert_not_called()

if __name__ == "__main__":
    unittest.main()