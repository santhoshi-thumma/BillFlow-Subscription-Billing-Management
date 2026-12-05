import unittest

from app.services.subscription_service import (
    is_valid_transition
)


class TestSubscriptionOperations(unittest.TestCase):

    def test_active_to_paused(self):
        self.assertTrue(
            is_valid_transition("active", "paused")
        )

    def test_paused_to_active(self):
        self.assertTrue(
            is_valid_transition("paused", "active")
        )

    def test_paused_to_cancelled(self):
        self.assertTrue(
            is_valid_transition("paused", "cancelled")
        )

    def test_trial_to_paused(self):
        self.assertFalse(
            is_valid_transition("trial", "paused")
        )

    def test_past_due_to_paused(self):
        self.assertFalse(
            is_valid_transition("past_due", "paused")
        )

    def test_cancelled_to_paused(self):
        self.assertFalse(
            is_valid_transition("cancelled", "paused")
        )

    def test_paused_to_trial(self):
        self.assertFalse(
            is_valid_transition("paused", "trial")
        )

    def test_paused_to_past_due(self):
        self.assertFalse(
            is_valid_transition("paused", "past_due")
        )

    def test_paused_to_paused(self):
        self.assertFalse(
            is_valid_transition("paused", "paused")
        )


if __name__ == "__main__":
    unittest.main()