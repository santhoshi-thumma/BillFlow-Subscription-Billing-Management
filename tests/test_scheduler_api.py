
"""
BillFlow Scheduler API Tests.

Tests scheduler status, authentication protection,
configuration and application lifecycle integration.
"""

import unittest

from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import get_current_user


class TestSchedulerAPI(unittest.TestCase):

    def setUp(self):

        self.client = TestClient(app)

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        self.user = SimpleNamespace(
            id=1,
            full_name="Test User",
            email="test@billflow.local",
            is_active=True,
            role="admin",
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.user
        )

        self.status_patcher = patch(
            "app.main.get_scheduler_status"
        )

        self.mock_status = (
            self.status_patcher.start()
        )

        self.addCleanup(
            self.status_patcher.stop
        )

        self.mock_status.return_value = {
            "enabled": False,
            "running": False,
            "job_id": "billflow_automatic_billing",
            "interval_minutes": 60,
            "timezone": "UTC",
            "default_tax_rate": "18.00",
            "next_run_time": None
        }


    def tearDown(self):

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

        self.client.close()


    # ==========================================
    # SCHEDULER STATUS TESTS
    # ==========================================

    def test_scheduler_status_success(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.status_code, 200
        )


    def test_scheduler_status_response(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.json(),
            self.mock_status.return_value
        )


    def test_scheduler_disabled(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertFalse(
            response.json()["enabled"]
        )


    def test_scheduler_not_running(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertFalse(
            response.json()["running"]
        )


    def test_scheduler_job_id(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.json()["job_id"],
            "billflow_automatic_billing"
        )


    def test_scheduler_interval(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.json()["interval_minutes"],
            60
        )


    def test_scheduler_timezone(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.json()["timezone"],
            "UTC"
        )


    def test_scheduler_tax_rate(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.json()["default_tax_rate"],
            "18.00"
        )


    def test_disabled_scheduler_next_run(self):

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertIsNone(
            response.json()["next_run_time"]
        )


    def test_running_scheduler_response(self):

        self.mock_status.return_value.update({
            "enabled": True,
            "running": True,
            "next_run_time":
                "2027-01-05T10:00:00+00:00"
        })

        response = self.client.get(
            "/scheduler/status"
        )

        data = response.json()

        self.assertEqual(
            response.status_code, 200
        )

        self.assertTrue(data["enabled"])

        self.assertTrue(data["running"])

        self.assertIsNotNone(
            data["next_run_time"]
        )


    # ==========================================
    # AUTHENTICATION TESTS
    # ==========================================

    def test_unauthorized_access(self):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get(
            "/scheduler/status"
        )

        self.assertEqual(
            response.status_code, 401
        )

        self.mock_status.assert_not_called()


    def test_invalid_access_token(self):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get(
            "/scheduler/status",
            headers={
                "Authorization":
                    "Bearer invalid_test_token"
            }
        )

        self.assertEqual(
            response.status_code, 401
        )

        self.mock_status.assert_not_called()


    def test_status_service_called_once(self):

        self.client.get(
            "/scheduler/status"
        )

        self.mock_status.assert_called_once()


    # ==========================================
    # HTTP METHOD AND DOCUMENTATION TESTS
    # ==========================================

    def test_unsupported_post_method(self):

        response = self.client.post(
            "/scheduler/status"
        )

        self.assertEqual(
            response.status_code, 405
        )


    def test_openapi_documentation(self):

        response = self.client.get(
            "/openapi.json"
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertIn(
            "/scheduler/status",
            response.json()["paths"]
        )


    def test_openapi_security(self):

        response = self.client.get(
            "/openapi.json"
        )

        endpoint = response.json()["paths"][
            "/scheduler/status"
        ]["get"]

        self.assertIn(
            "security", endpoint
        )


# ==========================================
# APPLICATION LIFECYCLE TESTS
# ==========================================

class TestSchedulerLifecycle(unittest.TestCase):

    @patch("app.main.stop_scheduler")
    @patch("app.main.start_scheduler")
    def test_scheduler_startup(
        self,
        mock_start,
        mock_stop
    ):

        with TestClient(app):

            mock_start.assert_called_once()

            mock_stop.assert_not_called()


    @patch("app.main.stop_scheduler")
    @patch("app.main.start_scheduler")
    def test_scheduler_shutdown(
        self,
        mock_start,
        mock_stop
    ):

        with TestClient(app):

            mock_start.assert_called_once()

        mock_stop.assert_called_once()


    @patch("app.main.stop_scheduler")
    @patch("app.main.start_scheduler")
    def test_scheduler_startup_failure(
        self,
        mock_start,
        mock_stop
    ):

        mock_start.side_effect = RuntimeError(
            "Scheduler startup failed"
        )

        with self.assertRaises(RuntimeError):

            with TestClient(app):

                pass

        mock_start.assert_called_once()

        mock_stop.assert_called_once()


if __name__ == "__main__":

    unittest.main()
