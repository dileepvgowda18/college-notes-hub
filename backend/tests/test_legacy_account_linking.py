import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import psycopg2
from werkzeug.security import generate_password_hash


_test_environment = patch.dict(
    os.environ,
    {"DATABASE_URL": "postgresql://test:test@localhost/test"},
)
_test_environment.start()
_database_connect = patch("psycopg2.connect")
_database_connect.start()
from backend import app as api
_database_connect.stop()
_test_environment.stop()

from backend.auth import decorators


class FakeCursor:
    def __init__(self, row=None, rows=None):
        self.row = row
        self.rows = rows or []

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, results=None, execute_error=None, execute_error_at=1):
        self.results = list(results or [])
        self.execute_error = execute_error
        self.execute_error_at = execute_error_at
        self.calls = []
        self.committed = False
        self.rollback_count = 0
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))
        if (
            self.execute_error is not None
            and len(self.calls) == self.execute_error_at
        ):
            raise self.execute_error
        if self.results:
            result = self.results.pop(0)
            if isinstance(result, FakeCursor):
                return result
            if isinstance(result, list):
                return FakeCursor(rows=result)
            return FakeCursor(row=result)
        return FakeCursor()

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rollback_count += 1

    def close(self):
        self.closed = True


class UniqueMappingConflict(psycopg2.IntegrityError):
    @property
    def diag(self):
        return SimpleNamespace(constraint_name="users_auth_user_id_key")


class LegacyAccountLinkingTests(unittest.TestCase):
    subject = "00000000-0000-0000-0000-000000000123"
    legacy_email = "legacy@example.invalid"
    password = "correct legacy password"

    @classmethod
    def setUpClass(cls):
        cls.client = api.app.test_client()

    def setUp(self):
        api.LEGACY_LINK_ATTEMPTS.clear()
        self.user = {
            "id": 73,
            "email": self.legacy_email,
            "password_hash": generate_password_hash(self.password),
            "auth_user_id": None,
            "password_auth_enabled": True,
        }
        self.supabase_user = {
            "id": self.subject,
            "email": self.legacy_email,
            "email_confirmed_at": "2026-11-10T00:00:00Z",
        }
        self.jwt_patch = patch.object(
            decorators,
            "verify_supabase_jwt",
            return_value={"sub": self.subject, "aud": "authenticated"},
        )
        self.jwt_patch.start()
        self.addCleanup(self.jwt_patch.stop)

        self.auth_user_patch = patch.object(
            api,
            "_get_supabase_auth_user",
            return_value=self.supabase_user,
        )
        self.auth_user_patch.start()
        self.addCleanup(self.auth_user_patch.stop)

    def _post(self, payload=None):
        return self.client.post(
            "/api/auth/link-legacy",
            headers={"Authorization": "Bearer mocked-access-token"},
            json=payload if payload is not None else {
                "legacy_email": self.legacy_email,
                "password": self.password,
            },
        )

    def _connection_for_success(self, updated_row=None):
        return FakeConnection([
            [self.user],
            None,
            {"id": self.user["id"]} if updated_row is None else updated_row,
        ])

    def test_successful_link_preserves_legacy_user_and_updates_only_mapping(self):
        connection = self._connection_for_success()
        with patch.object(api, "get_db", return_value=connection):
            response = self._post({
                "legacy_email": "  LEGACY@example.invalid ",
                "password": self.password,
            })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "success": True,
            "message": "Account linked successfully.",
            "already_linked": False,
        })
        update_query, update_params = connection.calls[-1]
        self.assertIn("SET auth_user_id = %s", update_query)
        self.assertIn("auth_user_id IS NULL", update_query)
        self.assertIn("RETURNING id", update_query)
        self.assertEqual(update_params, (self.subject, self.user["id"]))
        self.assertIn("FOR UPDATE", connection.calls[0][0])
        self.assertTrue(connection.committed)
        self.assertEqual(connection.rollback_count, 0)
        self.assertTrue(connection.closed)
        self.assertNotIn(self.password, response.get_data(as_text=True))
        self.assertNotIn(self.user["password_hash"], response.get_data(as_text=True))

    def test_account_linking_normalizes_ascii_whitespace_and_uppercase_consistently(self):
        self.user["email"] = "\t\nLEGACY@EXAMPLE.INVALID\r\v\f "
        connection = self._connection_for_success()
        with patch.object(api, "get_db", return_value=connection):
            response = self._post({
                "legacy_email": "\t\nLEGACY@EXAMPLE.INVALID\r\v\f ",
                "password": self.password,
            })

        self.assertEqual(response.status_code, 200)
        lookup_query, params = connection.calls[0]
        self.assertIn("btrim(email, ' ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13))", lookup_query)
        self.assertIn("translate(", lookup_query)
        self.assertEqual(params, (self.legacy_email,))

    def test_wrong_password_fails_generically_and_rolls_back(self):
        connection = FakeConnection([[self.user]])
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db", return_value=connection),
        ):
            response = self._post({
                "legacy_email": self.legacy_email,
                "password": "wrong password",
            })

        self._assert_failure_category(
            response,
            logs,
            "password_mismatch_or_unsupported_hash",
        )
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_unknown_email_fails_generically_and_rolls_back(self):
        connection = FakeConnection([[]])
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db", return_value=connection),
        ):
            response = self._post({
                "legacy_email": "unknown@example.invalid",
                "password": self.password,
            })

        self._assert_failure_category(response, logs, "legacy_account_not_found")
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_multiple_matching_accounts_fail_generically(self):
        duplicate_user = {**self.user, "id": 74}
        connection = FakeConnection([[self.user, duplicate_user]])
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db", return_value=connection),
        ):
            response = self._post()

        self._assert_failure_category(response, logs, "multiple_legacy_accounts")
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_supabase_email_mismatch_fails_generically(self):
        self.supabase_user["email"] = "different@example.invalid"
        connection = FakeConnection([[self.user]])
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db", return_value=connection),
        ):
            response = self._post()

        self._assert_failure_category(response, logs, "email_mismatch")
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_unconfirmed_supabase_email_fails_without_database_access(self):
        self.supabase_user["email_confirmed_at"] = None
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db") as get_db,
        ):
            response = self._post()

        self._assert_failure_category(response, logs, "supabase_email_unconfirmed")
        get_db.assert_not_called()

    def test_missing_supabase_email_fails_with_safe_diagnostic(self):
        self.supabase_user["email"] = None
        with self.assertLogs(api.app.logger, level="WARNING") as logs, patch.object(
            api,
            "get_db",
        ) as get_db:
            response = self._post()

        self._assert_failure_category(response, logs, "supabase_email_missing")
        get_db.assert_not_called()

    def test_password_disabled_accounts_cannot_be_linked(self):
        self.user["password_auth_enabled"] = False
        connection = FakeConnection([[self.user]])
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db", return_value=connection),
            patch.object(api, "check_password_hash") as check_hash,
        ):
            response = self._post()

        self._assert_failure_category(response, logs, "legacy_password_auth_disabled")
        check_hash.assert_not_called()
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_unsupported_password_hash_fails_with_same_safe_category(self):
        connection = FakeConnection([[self.user]])
        with (
            self.assertLogs(api.app.logger, level="WARNING") as logs,
            patch.object(api, "get_db", return_value=connection),
            patch.object(
                api,
                "check_password_hash",
                side_effect=ValueError("unsupported hash format"),
            ),
        ):
            response = self._post()

        self._assert_failure_category(
            response,
            logs,
            "password_mismatch_or_unsupported_hash",
        )
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_already_linked_to_same_uuid_returns_safe_success(self):
        self.user["auth_user_id"] = self.subject
        connection = FakeConnection([[self.user]])
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["already_linked"])
        self.assertFalse(connection.committed)
        self.assertEqual(connection.rollback_count, 1)
        self.assertEqual(len(connection.calls), 1)
        self.assertTrue(connection.closed)

    def test_already_linked_to_different_uuid_is_not_reassigned(self):
        self.user["auth_user_id"] = "00000000-0000-0000-0000-000000000999"
        connection = FakeConnection([[self.user]])
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertFalse(response.get_json()["success"])
        self.assertEqual(len(connection.calls), 1)
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_uuid_already_mapped_to_another_user_is_rejected(self):
        connection = FakeConnection([
            [self.user],
            {"id": 99},
        ])
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertFalse(response.get_json()["success"])
        self.assertEqual(len(connection.calls), 2)
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_conditional_update_losing_concurrent_race_returns_conflict(self):
        connection = FakeConnection([
            [self.user],
            None,
            None,
        ])
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertFalse(response.get_json()["success"])
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_unique_constraint_race_returns_safe_conflict(self):
        connection = FakeConnection(
            [[self.user], None],
            execute_error=UniqueMappingConflict("sensitive database detail"),
            execute_error_at=3,
        )
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertNotIn("sensitive database detail", response.get_data(as_text=True))
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_database_errors_roll_back_close_and_return_generic_server_error(self):
        connection = FakeConnection(
            execute_error=psycopg2.OperationalError("sensitive database detail")
        )
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("sensitive database detail", response.get_data(as_text=True))
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_unexpected_database_operation_errors_roll_back_and_close(self):
        connection = FakeConnection(
            execute_error=ValueError("sensitive internal detail")
        )
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("sensitive internal detail", response.get_data(as_text=True))
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_admin_auth_lookup_failure_does_not_expose_details(self):
        with patch.object(
            api,
            "_get_supabase_auth_user",
            side_effect=api.SupabaseAuthLookupError("private service detail"),
        ), patch.object(api, "get_db") as get_db:
            response = self._post()

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private service detail", response.get_data(as_text=True))
        get_db.assert_not_called()

    def test_admin_lookup_rejects_production_http_before_request(self):
        with patch.dict(api.app.config, {
            "SUPABASE_URL": "http://localhost:54321",
            "SUPABASE_SERVICE_ROLE_KEY": "test-service-key",
            "APP_ENV": "production",
            "SUPABASE_ALLOW_HTTP_LOCAL": True,
        }), patch.object(api, "_open_supabase_request") as open_request:
            with self.assertRaises(api.SupabaseAuthLookupError):
                self.auth_user_patch.temp_original(self.subject)

        open_request.assert_not_called()

    def test_admin_lookup_accepts_https_in_production(self):
        response = unittest.mock.MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps({
            "id": self.subject,
            "email": self.legacy_email,
            "email_confirmed_at": "2026-11-10T00:00:00Z",
        }).encode("utf-8")
        with patch.dict(api.app.config, {
            "SUPABASE_URL": "https://project.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "test-service-key",
            "APP_ENV": "production",
            "SUPABASE_ALLOW_HTTP_LOCAL": False,
        }), patch.object(api, "_open_supabase_request", return_value=response) as open_request:
            user = self.auth_user_patch.temp_original(self.subject)

        self.assertEqual(user["id"], self.subject)
        self.assertTrue(open_request.call_args.args[0].full_url.startswith("https://"))

    def test_admin_lookup_never_sends_service_key_over_development_http(self):
        with patch.dict(api.app.config, {
            "SUPABASE_URL": "http://127.0.0.1:54321",
            "SUPABASE_SERVICE_ROLE_KEY": "test-service-key",
            "APP_ENV": "development",
            "SUPABASE_ALLOW_HTTP_LOCAL": True,
        }), patch.object(api, "_open_supabase_request") as open_request:
            with self.assertRaises(api.SupabaseAuthLookupError):
                self.auth_user_patch.temp_original(self.subject)

        open_request.assert_not_called()

    def test_storage_never_sends_service_key_to_production_http(self):
        with patch.dict(api.app.config, {
            "SUPABASE_URL": "http://localhost:54321",
            "SUPABASE_SERVICE_ROLE_KEY": "test-service-key",
            "APP_ENV": "production",
            "SUPABASE_ALLOW_HTTP_LOCAL": True,
        }), patch.object(api, "_open_supabase_request") as open_request:
            with self.assertRaises(api.StorageError):
                api.storage_request("DELETE", "documents", "example.pdf")

        open_request.assert_not_called()

    def test_privileged_supabase_requests_do_not_follow_redirects(self):
        handler = api._NoRedirectHandler()
        redirect = handler.redirect_request(
            api.Request("https://project.supabase.co/auth/v1/admin/users/id"),
            None,
            302,
            "Found",
            {},
            "http://attacker.example/",
        )

        self.assertIsNone(redirect)

    def test_link_body_rejects_identity_fields_from_client(self):
        with patch.object(api, "get_db") as get_db:
            response = self._post({
                "legacy_email": self.legacy_email,
                "password": self.password,
                "auth_user_id": "00000000-0000-0000-0000-000000000999",
                "user_id": 999,
            })

        self.assertEqual(response.status_code, 400)
        get_db.assert_not_called()

    def test_rate_limit_blocks_attempts_after_configured_limit(self):
        connections = [self._connection_for_success() for _ in range(5)]
        with patch.object(api, "get_db", side_effect=connections) as get_db:
            for _ in range(api.LEGACY_LINK_MAX_ATTEMPTS):
                response = self._post()
                self.assertEqual(response.status_code, 200)

            response = self._post()

        self.assertEqual(response.status_code, 429)
        self.assertEqual(get_db.call_count, api.LEGACY_LINK_MAX_ATTEMPTS)
        self.assertTrue(all(connection.closed for connection in connections))

    def _assert_generic_auth_failure(self, response):
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json(), api.LEGACY_LINK_AUTH_FAILURE)
        self.assertNotIn(self.legacy_email, response.get_data(as_text=True))
        self.assertNotIn(self.password, response.get_data(as_text=True))
        self.assertNotIn(self.user["password_hash"], response.get_data(as_text=True))

    def _assert_failure_category(self, response, logs, category):
        self._assert_generic_auth_failure(response)
        output = "\n".join(logs.output)
        self.assertIn(f"category={category}", output)
        self.assertNotIn(self.legacy_email, output)
        self.assertNotIn(self.password, output)
        self.assertNotIn(self.user["password_hash"], output)
        self.assertNotIn(category, response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
