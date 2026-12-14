import os
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import psycopg2
from werkzeug.security import check_password_hash, generate_password_hash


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
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self, rows=None, error_at=None, error=None):
        self.rows = rows or {}
        self.error_at = error_at
        self.error = error
        self.calls = []
        self.committed = False
        self.rollback_count = 0
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))
        call_number = len(self.calls)
        if self.error_at == call_number:
            raise self.error
        return FakeCursor(self.rows.get(call_number))

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rollback_count += 1

    def close(self):
        self.closed = True


class UniqueConflict(psycopg2.IntegrityError):
    def __init__(self, constraint_name):
        super().__init__("private database detail")
        self.constraint_name = constraint_name

    @property
    def diag(self):
        return SimpleNamespace(constraint_name=self.constraint_name)


class ProfileBootstrapTests(unittest.TestCase):
    subject = "00000000-0000-0000-0000-000000000123"
    email = "new.user@example.invalid"
    profile = {
        "name": "New User",
        "college": "Example College",
        "department": "Computer Science",
        "semester": "3",
    }

    @classmethod
    def setUpClass(cls):
        cls.client = api.app.test_client()

    def setUp(self):
        self.auth_user = {
            "id": self.subject,
            "email": self.email,
            "email_confirmed_at": "2026-11-10T00:00:00Z",
        }
        self.jwt_patch = patch.object(
            decorators,
            "verify_supabase_jwt",
            return_value={"sub": self.subject, "aud": "authenticated"},
        )
        self.jwt_patch.start()
        self.addCleanup(self.jwt_patch.stop)

        self.admin_patch = patch.object(
            api,
            "_get_supabase_auth_user",
            return_value=self.auth_user,
        )
        self.admin_patch.start()
        self.addCleanup(self.admin_patch.stop)

    def _post(self, payload=None):
        return self.client.post(
            "/api/auth/bootstrap",
            headers={"Authorization": "Bearer verified-test-token"},
            json=self.profile if payload is None else payload,
        )

    def test_email_normalization_uses_only_ascii_whitespace_and_ascii_casefolding(self):
        variants = (
            ("  New.User@Example.Invalid  ", self.email),
            ("\tNew.User@Example.Invalid\t", self.email),
            ("\nNew.User@Example.Invalid\n", self.email),
            ("\rNew.User@Example.Invalid\r", self.email),
            ("\vNew.User@Example.Invalid\v", self.email),
            ("\fNew.User@Example.Invalid\f", self.email),
        )
        for value, expected in variants:
            with self.subTest(value=repr(value)):
                self.assertEqual(api._normalize_email(value), expected)

    def test_duplicate_email_with_ascii_whitespace_and_case_is_rejected(self):
        stored_email = "\t\nNEW.USER@EXAMPLE.INVALID\r\v\f "
        connection = FakeConnection(rows={
            1: None,
            2: {"id": 17, "email": stored_email},
        })
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        duplicate_query, params = connection.calls[1]
        self.assertIn("btrim(email, ' ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13))", duplicate_query)
        self.assertIn("translate(", duplicate_query)
        self.assertEqual(params, (self.email,))
        self.assertFalse(any("INSERT INTO" in query for query, _ in connection.calls))
        self.assertTrue(connection.closed)

    def test_duplicate_preflight_and_unique_index_share_normalization_expression(self):
        migration_path = Path(__file__).parents[1] / "migrations" / "003_unique_normalized_user_email.sql"
        migration = migration_path.read_text(encoding="utf-8")
        expected_trim_expression = (
            "btrim(\n"
            "                email,\n"
            "                ' ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13)\n"
            "            )"
        )
        self.assertEqual(migration.count(expected_trim_expression), 2)
        self.assertEqual(migration.count("'ABCDEFGHIJKLMNOPQRSTUVWXYZ'"), 2)
        self.assertEqual(migration.count("'abcdefghijklmnopqrstuvwxyz'"), 2)

    def test_confirmed_user_is_created_with_server_identity_and_disabled_password(self):
        connection = FakeConnection(rows={1: None, 2: None, 3: {"id": 902}})
        with (
            patch.object(api, "get_db", return_value=connection),
            patch.object(api.secrets, "token_urlsafe", return_value="never-return-this-secret"),
        ):
            response = self._post()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {
            "success": True,
            "already_bootstrapped": False,
            "application_user_id": 902,
        })
        query, params = connection.calls[2]
        self.assertIn("INSERT INTO public.users", query)
        self.assertIn("auth_user_id", query)
        self.assertIn("password_auth_enabled", query)
        self.assertIn("FALSE", query)
        self.assertEqual(params[0], self.profile["name"])
        self.assertEqual(params[1], self.email)
        self.assertTrue(check_password_hash(params[2], "never-return-this-secret"))
        self.assertNotEqual(params[2], "never-return-this-secret")
        self.assertEqual(params[7], self.subject)
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)
        self.assertNotIn("never-return-this-secret", response.get_data(as_text=True))
        self.assertNotIn(params[2], response.get_data(as_text=True))

    def test_retry_for_same_subject_and_email_is_idempotent(self):
        connection = FakeConnection(rows={
            1: {"id": 902, "email": f" {self.email.upper()} "},
        })
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "success": True,
            "already_bootstrapped": True,
            "application_user_id": 902,
        })
        self.assertEqual(len(connection.calls), 1)
        self.assertFalse(connection.committed)
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_unconfirmed_email_is_rejected_before_database_access(self):
        self.auth_user["email_confirmed_at"] = None
        with patch.object(api, "get_db") as get_db:
            response = self._post()

        self.assertEqual(response.status_code, 401)
        get_db.assert_not_called()

    def test_email_must_come_from_auth_admin_response(self):
        self.auth_user["email"] = ""
        with patch.object(api, "get_db") as get_db:
            response = self._post()

        self.assertEqual(response.status_code, 401)
        get_db.assert_not_called()

    def test_existing_legacy_email_is_never_claimed_or_modified(self):
        connection = FakeConnection(rows={
            1: None,
            2: {"id": 17},
        })
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(connection.calls), 2)
        self.assertFalse(any("INSERT INTO" in query for query, _ in connection.calls))
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_subject_already_mapped_to_different_email_is_rejected(self):
        connection = FakeConnection(rows={
            1: {"id": 17, "email": "other@example.invalid"},
        })
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(connection.calls), 1)
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_extra_identity_fields_are_rejected(self):
        with patch.object(api, "get_db") as get_db:
            response = self._post({
                **self.profile,
                "email": self.email,
                "auth_user_id": self.subject,
                "user_id": 902,
            })

        self.assertEqual(response.status_code, 400)
        get_db.assert_not_called()

    def test_same_subject_concurrent_insert_is_re_read_and_returned_as_retry(self):
        connection = FakeConnection(
            rows={
                1: None,
                2: None,
                4: {"id": 902, "email": self.email},
            },
            error_at=3,
            error=UniqueConflict("users_auth_user_id_key"),
        )
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["already_bootstrapped"])
        self.assertEqual(len(connection.calls), 4)
        self.assertEqual(connection.rollback_count, 2)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_concurrent_normalized_email_conflict_returns_safe_conflict(self):
        connection = FakeConnection(
            rows={1: None, 2: None},
            error_at=3,
            error=UniqueConflict("users_normalized_email_key"),
        )
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 409)
        self.assertNotIn("private database detail", response.get_data(as_text=True))
        self.assertEqual(connection.rollback_count, 1)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_database_failure_rolls_back_and_closes(self):
        connection = FakeConnection(
            error_at=1,
            error=psycopg2.OperationalError("private database detail"),
        )
        with patch.object(api, "get_db", return_value=connection):
            response = self._post()

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private database detail", response.get_data(as_text=True))
        self.assertEqual(connection.rollback_count, 1)
        self.assertTrue(connection.closed)

    def test_password_disabled_users_cannot_use_legacy_login(self):
        password_hash = generate_password_hash("not-the-user-password")
        connection = FakeConnection(rows={
            1: {
                "id": 902,
                "name": self.profile["name"],
                "email": self.email,
                "password_hash": password_hash,
                "password_auth_enabled": False,
            },
        })
        with patch.object(api, "get_db", return_value=connection):
            response = self.client.post(
                "/api/login",
                json={"email": self.email, "password": "attempt"},
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["message"], "Invalid email or password")
        self.assertTrue(connection.closed)

    def test_password_disabled_users_receive_generic_forgot_password_response(self):
        api.RESET_REQUESTS.clear()
        connection = FakeConnection(rows={
            1: {"id": 902, "password_auth_enabled": False},
        })
        with (
            patch.object(api, "get_db", return_value=connection),
            patch.dict(os.environ, {
                "MAIL_SERVER": "smtp.example.invalid",
                "MAIL_USERNAME": "test@example.invalid",
                "MAIL_PASSWORD": "test-only",
            }),
        ):
            response = self.client.post(
                "/api/forgot-password",
                json={"email": self.email},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "success": True,
            "message": api.RESET_RESPONSE,
        })
        self.assertEqual(len(connection.calls), 1)
        self.assertTrue(connection.closed)

    def test_development_mode_cannot_return_reset_url_when_email_delivery_fails(self):
        api.RESET_REQUESTS.clear()
        connection = FakeConnection(rows={
            1: {"id": 902, "password_auth_enabled": True},
        })
        with (
            patch.object(api, "get_db", return_value=connection),
            patch.object(api, "send_reset_email", return_value=False),
            patch.dict(os.environ, {
                "RESET_PASSWORD_DEV_MODE": "true",
                "MAIL_SERVER": "smtp.example.invalid",
                "MAIL_USERNAME": "test@example.invalid",
                "MAIL_PASSWORD": "test-only",
            }),
            patch.dict(api.app.config, {"APP_ENV": "development"}),
        ):
            response = self.client.post(
                "/api/forgot-password",
                json={"email": self.email},
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("development_reset_url", response.get_json())
        self.assertTrue(connection.closed)

    def test_password_disabled_users_cannot_use_legacy_reset_token(self):
        connection = FakeConnection(rows={
            1: {
                "id": 902,
                "reset_token_hash": api.hash_reset_token("one-time-token"),
                "reset_token_expires_at": "9999999999",
                "password_auth_enabled": False,
            },
        })
        with patch.object(api, "get_db", return_value=connection):
            response = self.client.post(
                "/api/reset-password",
                json={"token": "one-time-token", "password": "new-password"},
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "invalid")
        self.assertEqual(len(connection.calls), 1)
        self.assertTrue(connection.closed)


if __name__ == "__main__":
    unittest.main()
