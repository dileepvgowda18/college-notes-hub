import os
import unittest
from unittest.mock import patch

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
    def __init__(self, rows=None):
        self.rows = rows or {}
        self.calls = []
        self.committed = False
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))
        return FakeCursor(self.rows.get(len(self.calls)))

    def commit(self):
        self.committed = True

    def rollback(self):
        pass

    def close(self):
        self.closed = True


class RegistrationNameValidationTests(unittest.TestCase):
    subject = "00000000-0000-0000-0000-000000000999"
    email = "student@example.invalid"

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

    def _post_register(self, name):
        return self.client.post(
            "/api/register",
            json={
                "name": name,
                "email": self.email,
                "college": "Example College",
                "department": "Computer Science",
                "semester": "3",
                "password": "password123",
            },
        )

    def _post_bootstrap(self, name):
        return self.client.post(
            "/api/auth/bootstrap",
            headers={"Authorization": "Bearer verified-test-token"},
            json={
                "name": name,
                "college": "Example College",
                "department": "Computer Science",
                "semester": "3",
            },
        )

    def test_register_accepts_and_trims_valid_unicode_names(self):
        valid_names = [
            ("  Anne-Marie  ", "Anne-Marie"),
            ("O'Connor", "O'Connor"),
            ("O\u2019Connor", "O\u2019Connor"),
            ("Jos\u00e9 Garc\u00eda", "Jos\u00e9 Garc\u00eda"),
            ("\u674e\u660e", "\u674e\u660e"),
            ("\u0905\u092e\u093f\u0924 \u0936\u0930\u094d\u092e\u093e", "\u0905\u092e\u093f\u0924 \u0936\u0930\u094d\u092e\u093e"),
        ]
        for raw_name, expected_name in valid_names:
            with self.subTest(name=raw_name):
                connection = FakeConnection(rows={1: None})
                with patch.object(api, "get_db", return_value=connection):
                    response = self._post_register(raw_name)

                self.assertEqual(response.status_code, 201)
                insert_query, params = connection.calls[1]
                self.assertIn("INSERT INTO public.users", insert_query)
                self.assertEqual(params[0], expected_name)
                self.assertTrue(connection.committed)
                self.assertTrue(connection.closed)

    def test_bootstrap_accepts_and_trims_valid_unicode_names(self):
        valid_names = [
            ("  Anne-Marie  ", "Anne-Marie"),
            ("O\u2019Connor", "O\u2019Connor"),
            ("Fran\u00e7ois M\u00fcller", "Fran\u00e7ois M\u00fcller"),
            ("\u0645\u062d\u0645\u062f", "\u0645\u062d\u0645\u062f"),
        ]
        for raw_name, expected_name in valid_names:
            with self.subTest(name=raw_name):
                connection = FakeConnection(rows={1: None, 2: None, 3: {"id": 101}})
                with patch.object(api, "get_db", return_value=connection):
                    response = self._post_bootstrap(raw_name)

                self.assertEqual(response.status_code, 201)
                insert_query, params = connection.calls[2]
                self.assertIn("INSERT INTO public.users", insert_query)
                self.assertEqual(params[0], expected_name)

    def test_register_and_bootstrap_reject_digits(self):
        for bad_name in ("123", "John123"):
            with self.subTest(name=bad_name):
                with patch.object(api, "get_db") as get_db:
                    reg_res = self._post_register(bad_name)
                    boot_res = self._post_bootstrap(bad_name)

                self.assertEqual(reg_res.status_code, 400)
                self.assertEqual(reg_res.get_json()["message"], "Name can't contain numbers.")
                self.assertEqual(boot_res.status_code, 400)
                self.assertEqual(boot_res.get_json()["message"], "Name can't contain numbers.")
                get_db.assert_not_called()

    def test_register_and_bootstrap_reject_blank_input(self):
        for blank_name in ("", "   ", "\t\n"):
            with self.subTest(name=repr(blank_name)):
                with patch.object(api, "get_db") as get_db:
                    reg_res = self._post_register(blank_name)
                    boot_res = self._post_bootstrap(blank_name)

                self.assertEqual(reg_res.status_code, 400)
                self.assertEqual(reg_res.get_json()["message"], "Full name is required.")
                self.assertEqual(boot_res.status_code, 400)
                self.assertEqual(boot_res.get_json()["message"], "Full name is required.")
                get_db.assert_not_called()

    def test_register_and_bootstrap_reject_punctuation_only_input(self):
        for punct_name in ("-", "---", "'", "\u2019", "- '", "  ---  "):
            with self.subTest(name=punct_name):
                with patch.object(api, "get_db") as get_db:
                    reg_res = self._post_register(punct_name)
                    boot_res = self._post_bootstrap(punct_name)

                self.assertEqual(reg_res.status_code, 400)
                self.assertEqual(
                    reg_res.get_json()["message"],
                    "Name must contain at least one letter.",
                )
                self.assertEqual(boot_res.status_code, 400)
                self.assertEqual(
                    boot_res.get_json()["message"],
                    "Name must contain at least one letter.",
                )
                get_db.assert_not_called()

    def test_register_and_bootstrap_reject_special_characters(self):
        for special_name in ("John@Doe", "Jane_Doe", "Alice!"):
            with self.subTest(name=special_name):
                with patch.object(api, "get_db") as get_db:
                    reg_res = self._post_register(special_name)
                    boot_res = self._post_bootstrap(special_name)

                self.assertEqual(reg_res.status_code, 400)
                self.assertEqual(
                    reg_res.get_json()["message"],
                    "Name can only contain letters, spaces, hyphens, and apostrophes.",
                )
                self.assertEqual(boot_res.status_code, 400)
                self.assertEqual(
                    boot_res.get_json()["message"],
                    "Name can only contain letters, spaces, hyphens, and apostrophes.",
                )
                get_db.assert_not_called()


if __name__ == "__main__":
    unittest.main()
