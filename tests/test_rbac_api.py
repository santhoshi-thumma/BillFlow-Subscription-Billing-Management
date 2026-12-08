import unittest

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user
from app.security import create_access_token


class TestRBACSecurity(unittest.TestCase):

    def setUp(self):
        self.original_overrides = app.dependency_overrides.copy()

        self.mock_db = MagicMock()

        app.dependency_overrides[get_db] = lambda: self.mock_db

        self.client = TestClient(app)

        self.admin_user = SimpleNamespace(
            id=1,
            full_name="Test Administrator",
            email="admin@example.com",
            is_active=True,
            role="admin",
            created_at=datetime.now(timezone.utc),
        )

        self.regular_user = SimpleNamespace(
            id=2,
            full_name="Test Regular User",
            email="user@example.com",
            is_active=True,
            role="user",
            created_at=datetime.now(timezone.utc),
        )

        self.protected_endpoints = [
            "/plans",
            "/customers",
            "/subscriptions",
            "/invoices",
            "/payments",
            "/payments/summary",
            "/payments/failed",
            "/audit-logs",
            "/dashboard/summary",
            "/dashboard/revenue-by-plan",
            "/dashboard/subscription-metrics",
            "/dashboard/recent-activity",
            "/scheduler/status",
        ]

    def tearDown(self):
        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

    def authenticate_as(self, user):
        app.dependency_overrides[get_current_user] = (
            lambda: user
        )

    def test_regular_user_denied_business_endpoints(self):
        self.authenticate_as(self.regular_user)

        for endpoint in self.protected_endpoints:
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)

                self.assertEqual(
                    response.status_code,
                    403,
                    response.text,
                )

    def test_regular_user_can_access_profile(self):
        self.authenticate_as(self.regular_user)

        response = self.client.get("/auth/me")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "user")

    def test_admin_can_access_profile(self):
        self.authenticate_as(self.admin_user)

        response = self.client.get("/auth/me")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "admin")

    def test_unauthenticated_user_denied(self):
        app.dependency_overrides.pop(
            get_current_user, None
        )

        for endpoint in self.protected_endpoints:
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)

                self.assertEqual(
                    response.status_code,
                    401,
                    response.text,
                )

    def test_invalid_token_denied(self):
        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get(
            "/auth/me",
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_inactive_user_denied(self):
        app.dependency_overrides.pop(
            get_current_user, None
        )

        self.mock_db.get.return_value = SimpleNamespace(
            id=3,
            full_name="Inactive User",
            email="inactive@example.com",
            is_active=False,
            role="admin",
        )

        token = create_access_token(3)

        response = self.client.get(
            "/auth/me",
            headers={
                "Authorization": f"Bearer {token}"
            },
        )

        self.assertEqual(response.status_code, 401)

    def test_regular_user_cannot_create_business_records(self):
        self.authenticate_as(self.regular_user)

        endpoints = [
            "/plans",
            "/customers",
            "/subscriptions",
            "/payments/process",
            "/billing-cycles/generate",
            "/invoices/generate",
        ]

        for endpoint in endpoints:
            with self.subTest(endpoint=endpoint):
                response = self.client.post(
                    endpoint,
                    json={},
                )

                self.assertEqual(
                    response.status_code,
                    403,
                    response.text,
                )

    def test_signup_cannot_inject_admin_role(self):
        self.mock_db.scalar.return_value = None
        self.mock_db.execute.return_value.scalar_one_or_none.return_value = None

        def refresh_user(user):
            user.id = 100
            user.created_at = datetime.now(timezone.utc)

        self.mock_db.refresh.side_effect = refresh_user

        response = self.client.post(
            "/auth/signup",
            json={
                "full_name": "Security Test User",
                "email": "security@example.com",
                "password": "SecurityTest@123",
                "role": "admin",
            },
        )

        self.assertEqual(
            response.status_code,
            201,
            response.text,
        )

        self.assertEqual(response.json()["role"], "user")

        created_user = self.mock_db.add.call_args.args[0]

        self.assertEqual(created_user.role, "user")
    def test_regular_user_cannot_modify_business_records(self):
        self.authenticate_as(self.regular_user)

        protected_operations = [
            ("PUT", "/plans/999999999"),
            ("DELETE", "/plans/999999999"),
            ("PATCH", "/plans/999999999/archive"),
            ("PUT", "/customers/999999999"),
            ("PATCH", "/subscriptions/999999999/status"),
            ("POST", "/subscriptions/999999999/change-plan"),
            ("POST", "/subscriptions/999999999/resume"),
            ("POST", "/subscriptions/999999999/cancel"),
            ("POST", "/subscriptions/999999999/proration-preview"),
            ("POST", "/payments/999999999/refund"),
        ]

        for method, endpoint in protected_operations:
            with self.subTest(method=method, endpoint=endpoint):
                response = self.client.request(
                    method,
                    endpoint,
                    json={},
                )

                self.assertEqual(
                    response.status_code,
                    403,
                    response.text,
                )
    # ========================================================
    # FAILED PAYMENT QUEUE API TESTS
    # ========================================================

    def test_admin_can_access_failed_payment_queue(self):

        self.authenticate_as(self.admin_user)

        self.mock_db.execute.return_value.all.return_value = []

        response = self.client.get("/payments/failed")

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        self.assertEqual(response.json(), [])


    def test_failed_payment_queue_invalid_token(self):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get(
            "/payments/failed",
            headers={
                "Authorization": "Bearer invalid-token"
            },
        )

        self.assertEqual(response.status_code, 401)


    def test_failed_payment_queue_invalid_pagination(self):

        self.authenticate_as(self.admin_user)

        for parameters in (
            {"skip": -1},
            {"limit": 0},
            {"limit": 101},
        ):

            with self.subTest(parameters=parameters):

                response = self.client.get(
                    "/payments/failed",
                    params=parameters,
                )

                self.assertEqual(
                    response.status_code,
                    422,
                    response.text,
                )

        self.mock_db.execute.assert_not_called()


    def test_failed_payment_queue_invalid_date_range(self):

        self.authenticate_as(self.admin_user)

        response = self.client.get(
            "/payments/failed",
            params={
                "from_date": "2026-12-10",
                "to_date": "2026-12-01",
            },
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json()["detail"],
            "From date cannot be after to date",
        )

        self.mock_db.execute.assert_not_called()
if __name__ == "__main__":
    unittest.main()