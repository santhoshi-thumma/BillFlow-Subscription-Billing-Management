import unittest

from app.services.subscription_service import (
    is_valid_transition
)


class TestSubscriptionStateMachine(unittest.TestCase):

    def test_trial_to_active(self):
        self.assertTrue(
            is_valid_transition("trial", "active")
        )

    def test_trial_to_cancelled(self):
        self.assertTrue(
            is_valid_transition("trial", "cancelled")
        )

    def test_active_to_past_due(self):
        self.assertTrue(
            is_valid_transition("active", "past_due")
        )

    def test_active_to_cancelled(self):
        self.assertTrue(
            is_valid_transition("active", "cancelled")
        )

    def test_past_due_to_active(self):
        self.assertTrue(
            is_valid_transition("past_due", "active")
        )

    def test_past_due_to_cancelled(self):
        self.assertTrue(
            is_valid_transition("past_due", "cancelled")
        )

    def test_trial_to_past_due(self):
        self.assertFalse(
            is_valid_transition("trial", "past_due")
        )

    def test_active_to_trial(self):
        self.assertFalse(
            is_valid_transition("active", "trial")
        )

    def test_past_due_to_trial(self):
        self.assertFalse(
            is_valid_transition("past_due", "trial")
        )

    def test_cancelled_to_active(self):
        self.assertFalse(
            is_valid_transition("cancelled", "active")
        )

    def test_cancelled_to_trial(self):
        self.assertFalse(
            is_valid_transition("cancelled", "trial")
        )

    def test_cancelled_to_past_due(self):
        self.assertFalse(
            is_valid_transition("cancelled", "past_due")
        )

    def test_same_status(self):
        for status in [
            "trial", "active", "past_due", "cancelled"
        ]:
            with self.subTest(status=status):
                self.assertFalse(
                    is_valid_transition(status, status)
                )

    def test_unknown_status(self):
        self.assertFalse(
            is_valid_transition("active", "unknown")
        )


if __name__ == "__main__":
    unittest.main()