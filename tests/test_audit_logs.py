import unittest

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.database import get_db
from app.routers.auth import get_current_user


class TestAuditLogs(unittest.TestCase):

    def setUp(self):

        self.mock_db = MagicMock()

        self.mock_user = SimpleNamespace(
            id=1,
            email="admin@example.com",
            is_active=True,
            role="admin",
        )

        self.original_overrides = (
            app.dependency_overrides.copy()
        )

        app.dependency_overrides[get_db] = (
            lambda: self.mock_db
        )

        app.dependency_overrides[get_current_user] = (
            lambda: self.mock_user
        )

        self.client = TestClient(app)

        self.sample_log = {
            "id": 30,
            "entity_type": "customer",
            "entity_id": 4,
            "action": "updated",
            "old_value": {
                "company_name": "Nexora Technologies"
            },
            "new_value": {
                "company_name": "Nexora Digital Solutions"
            },
            "performed_by": "admin@example.com",
            "created_at": datetime.now(timezone.utc)
        }

    def tearDown(self):

        self.client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            self.original_overrides
        )

    # TEST 1: LIST AUDIT LOGS
    @patch(
        "app.routers.audit_logs.audit_service.list_audit_logs"
    )
    def test_list_audit_logs(self, mock_list):

        mock_list.return_value = [self.sample_log]

        response = self.client.get("/audit-logs")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["id"], 30)

    # TEST 2: GET AUDIT LOG BY ID
    @patch(
        "app.routers.audit_logs.audit_service.get_audit_log"
    )
    def test_get_audit_log_by_id(self, mock_get):

        mock_get.return_value = self.sample_log

        response = self.client.get("/audit-logs/30")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], 30)

        mock_get.assert_called_once_with(
            db=self.mock_db,
            log_id=30
        )

    # TEST 3: NONEXISTENT AUDIT LOG
    @patch(
        "app.routers.audit_logs.audit_service.get_audit_log"
    )
    def test_audit_log_not_found(self, mock_get):

        mock_get.side_effect = HTTPException(
            status_code=404,
            detail="Audit log not found"
        )

        response = self.client.get(
            "/audit-logs/999999"
        )

        self.assertEqual(response.status_code, 404)

    # TEST 4: INVALID AUDIT LOG ID
    def test_invalid_audit_log_id(self):

        response = self.client.get("/audit-logs/0")

        self.assertEqual(response.status_code, 422)

    # TEST 5: INVALID ENTITY ID
    def test_invalid_entity_id(self):

        response = self.client.get(
            "/audit-logs?entity_id=0"
        )

        self.assertEqual(response.status_code, 422)

    # TEST 6: MAXIMUM LIMIT VALIDATION
    def test_invalid_maximum_limit(self):

        response = self.client.get(
            "/audit-logs?limit=101"
        )

        self.assertEqual(response.status_code, 422)

    # TEST 7: MINIMUM LIMIT VALIDATION
    def test_invalid_minimum_limit(self):

        response = self.client.get(
            "/audit-logs?limit=0"
        )

        self.assertEqual(response.status_code, 422)

    # TEST 8: NEGATIVE OFFSET VALIDATION
    def test_negative_offset(self):

        response = self.client.get(
            "/audit-logs?skip=-1"
        )

        self.assertEqual(response.status_code, 422)

    # TEST 9: FILTER PARAMETERS
    @patch(
        "app.routers.audit_logs.audit_service.list_audit_logs"
    )
    def test_filter_parameters(self, mock_list):

        mock_list.return_value = [self.sample_log]

        response = self.client.get(
            "/audit-logs",
            params={
                "entity_type": "customer",
                "entity_id": 4,
                "action": "updated",
                "performed_by": "admin@example.com"
            }
        )

        self.assertEqual(response.status_code, 200)

        mock_list.assert_called_once_with(
            db=self.mock_db,
            entity_type="customer",
            entity_id=4,
            action="updated",
            performed_by="admin@example.com",
            customer_id=None,
            from_date=None,
            to_date=None,
            skip=0,
            limit=50
        )

    # TEST 10: PAGINATION PARAMETERS
    @patch(
        "app.routers.audit_logs.audit_service.list_audit_logs"
    )
    def test_pagination(self, mock_list):

        mock_list.return_value = []

        response = self.client.get(
            "/audit-logs?skip=5&limit=5"
        )

        self.assertEqual(response.status_code, 200)

        mock_list.assert_called_once_with(
            db=self.mock_db,
            entity_type=None,
            entity_id=None,
            action=None,
            performed_by=None,
            customer_id=None,
            from_date=None,
            to_date=None,
            skip=5,
            limit=5
        )

    # TEST 11: EMPTY AUDIT RESULTS
    @patch(
        "app.routers.audit_logs.audit_service.list_audit_logs"
    )
    def test_empty_audit_results(self, mock_list):

        mock_list.return_value = []

        response = self.client.get("/audit-logs")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    # TEST 12: UNAUTHORIZED ACCESS
    def test_unauthorized_access(self):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get("/audit-logs")

        self.assertEqual(response.status_code, 401)

    # TEST 13: UNAUTHORIZED INDIVIDUAL LOG ACCESS
    def test_unauthorized_log_access(self):

        app.dependency_overrides.pop(
            get_current_user, None
        )

        response = self.client.get("/audit-logs/30")

        self.assertEqual(response.status_code, 401)

    # TEST 14: OLD AND NEW VALUES
    @patch(
        "app.routers.audit_logs.audit_service.get_audit_log"
    )
    def test_old_and_new_values(self, mock_get):

        mock_get.return_value = self.sample_log

        response = self.client.get("/audit-logs/30")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["old_value"]["company_name"],
            "Nexora Technologies"
        )

        self.assertEqual(
            data["new_value"]["company_name"],
            "Nexora Digital Solutions"
        )

    # TEST 15: ENTITY TYPE LENGTH VALIDATION
    def test_entity_type_length(self):

        response = self.client.get(
            "/audit-logs",
            params={"entity_type": "a" * 51}
        )

        self.assertEqual(response.status_code, 422)

    # TEST 16: CUSTOMER FILTER
    @patch(
        "app.routers.audit_logs.audit_service.list_audit_logs"
    )
    def test_customer_filter(self, mock_list):

        mock_list.return_value = [self.sample_log]

        response = self.client.get(
            "/audit-logs",
            params={"customer_id": 4}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

        self.assertEqual(
            mock_list.call_args.kwargs["customer_id"],
            4
        )

    # TEST 17: INVALID CUSTOMER ID
    def test_invalid_customer_id(self):

        response = self.client.get(
            "/audit-logs?customer_id=0"
        )

        self.assertEqual(response.status_code, 422)

    # TEST 18: DATE RANGE FILTER
    @patch(
        "app.routers.audit_logs.audit_service.list_audit_logs"
    )
    def test_date_range_filter(self, mock_list):

        mock_list.return_value = []

        response = self.client.get(
            "/audit-logs",
            params={
                "from_date": "2026-12-01",
                "to_date": "2026-12-08"
            }
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text
        )

        self.assertIsNotNone(
            mock_list.call_args.kwargs["from_date"]
        )

        self.assertIsNotNone(
            mock_list.call_args.kwargs["to_date"]
        )

    # TEST 19: INVALID DATE FORMAT
    def test_invalid_date_format(self):

        response = self.client.get(
            "/audit-logs?from_date=invalid-date"
        )

        self.assertEqual(response.status_code, 422)

    # TEST 20: REGULAR USER LIST ACCESS
    def test_regular_user_list_access(self):

        self.mock_user.role = "user"

        response = self.client.get("/audit-logs")

        self.assertEqual(response.status_code, 403)

    # TEST 21: REGULAR USER DETAIL ACCESS
    def test_regular_user_detail_access(self):

        self.mock_user.role = "user"

        response = self.client.get("/audit-logs/30")

        self.assertEqual(response.status_code, 403)
if __name__ == "__main__":
    unittest.main()