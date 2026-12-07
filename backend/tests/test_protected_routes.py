import os
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.parse import quote

import psycopg2


# Storage calls are mocked for upload tests. File-serving proxy routes and
# view/download counters are not exercised here because their external storage
# and counter side effects are outside these authentication-focused tests.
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
    def __init__(self, row=None, rows=None, rowcount=1):
        self.row = row
        self.rows = rows or []
        self.rowcount = rowcount

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, results=None):
        self.results = list(results or [])
        self.calls = []
        self.closed = False

    def execute(self, query, params=None):
        self.calls.append((query, params))
        if self.results:
            result = self.results.pop(0)
            if isinstance(result, FakeCursor):
                return result
            return FakeCursor(row=result)
        return FakeCursor()

    def commit(self):
        pass

    def close(self):
        self.closed = True


class ProtectedRouteTests(unittest.TestCase):
    user = {
        "id": 41,
        "name": "Authenticated User",
        "email": "owner@example.invalid",
        "auth_user_id": "00000000-0000-0000-0000-000000000041",
    }
    claims = {"sub": user["auth_user_id"], "aud": "authenticated"}
    headers = {"Authorization": "Bearer mocked-token"}
    profile_fields = {
        "college": "Example College",
        "department": "Engineering",
        "semester": "3",
    }
    resource_fields = {
        "title": "Updated title",
        "description": "Updated description",
        "college": "Example College",
        "department": "Engineering",
        "semester": "3",
        "subject": "Computing",
        "year": "2026",
    }

    @classmethod
    def setUpClass(cls):
        cls.client = api.app.test_client()

    def _profile_row(self, **overrides):
        row = {
            "id": self.user["id"],
            "name": self.user["name"],
            "email": self.user["email"],
            "created_at": "2026-01-01",
            "college": "Example College",
            "department": "Engineering",
            "semester": "3",
            "profile_image": None,
            "avatar_filename": None,
            "total_downloads": 0,
            "total_views": 0,
        }
        row.update(overrides)
        return row

    def _profile_connection(self, updating=False):
        results = []
        if updating:
            results.extend([
                {"id": self.user["id"]},
                None,
                self._profile_row(),
            ])
        else:
            results.append(self._profile_row())
        results.extend([(0,)] * 9)
        return FakeConnection(results)

    def _authed(self, database_connections=()):
        verifier = patch.object(
            decorators,
            "verify_supabase_jwt",
            return_value=self.claims,
        )
        database = patch.object(
            api,
            "get_db",
            side_effect=list(database_connections),
        )
        return verifier, database

    def _request(self, method, path, *, authenticated=True, **kwargs):
        headers = dict(kwargs.pop("headers", {}))
        if authenticated:
            headers.update(self.headers)
        return getattr(self.client, method)(
            path,
            headers=headers,
            **kwargs,
        )

    def test_unauthenticated_protected_route_requests_return_401(self):
        protected_requests = [
            ("post", "/api/upload-note", {}),
            ("post", "/api/upload-question-paper", {}),
            ("post", "/api/upload-assignment", {}),
            ("put", "/api/notes/5", {"json": self.resource_fields}),
            ("delete", "/api/notes/5", {}),
            ("put", "/api/assignments/5", {"json": self.resource_fields}),
            ("delete", "/api/assignments/5", {}),
            ("put", "/api/question-papers/5", {"json": self.resource_fields}),
            ("delete", "/api/question-papers/5", {}),
            ("get", "/api/profile", {}),
            ("put", "/api/profile", {"json": self.profile_fields}),
            ("post", "/api/favorites", {"json": {"note_id": 5}}),
            ("get", "/api/favorites", {}),
            ("delete", "/api/favorites/5", {}),
            ("post", "/api/ratings", {"json": {"note_id": 5, "rating": 4}}),
            ("get", "/api/my-ratings", {}),
            ("post", "/api/comments", {"json": {"note_id": 5, "comment": "text"}}),
            ("delete", "/api/comments/5", {}),
        ]
        with patch.object(decorators, "verify_supabase_jwt") as verify, patch.object(
            api, "get_db"
        ) as get_db:
            for method, path, kwargs in protected_requests:
                with self.subTest(method=method, path=path):
                    response = self._request(
                        method,
                        path,
                        authenticated=False,
                        **kwargs,
                    )
                    self.assertEqual(response.status_code, 401)

        verify.assert_not_called()
        get_db.assert_not_called()

    def test_authenticated_user_reads_own_profile_even_with_other_email_path(self):
        connection = self._profile_connection()
        verifier, database = self._authed([self._auth_connection(), connection])
        with verifier, database:
            response = self._request(
                "get",
                f"/api/profile/{quote('other@example.invalid', safe='')}",
                query_string={"email": "another@example.invalid"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["profile"]["email"], self.user["email"])
        self.assertEqual(connection.calls[0][1], (self.user["id"],))
        self.assertTrue(connection.closed)

    def test_profile_update_cannot_target_another_users_id_or_email(self):
        connection = self._profile_connection(updating=True)
        verifier, database = self._authed([self._auth_connection(), connection])
        with verifier, database:
            response = self._request(
                "put",
                f"/api/profile/{quote('other@example.invalid', safe='')}",
                query_string={"email": "another@example.invalid"},
                json=self.profile_fields,
            )

        self.assertEqual(response.status_code, 200)
        update_call = next(
            call for call in connection.calls if "UPDATE public.users" in call[0]
        )
        self.assertEqual(update_call[1][-1], self.user["id"])
        self.assertTrue(connection.closed)

    def test_nonowners_cannot_edit_or_delete_notes_assignments_or_papers(self):
        routes = [
            ("notes", "/api/notes/5"),
            ("assignments", "/api/assignments/5"),
            ("question_papers", "/api/question-papers/5"),
        ]
        for resource, path in routes:
            for method in ("put", "delete"):
                with self.subTest(resource=resource, method=method):
                    auth_connection = self._auth_connection()
                    resource_connection = FakeConnection([
                        {
                            "uploader_email": "another-user@example.invalid",
                            "filename": "private.pdf",
                        }
                    ])
                    verifier, database = self._authed([
                        auth_connection,
                        resource_connection,
                    ])
                    with patch.object(api, "delete_storage_file") as delete_file:
                        with verifier, database:
                            kwargs = (
                                {"json": self.resource_fields}
                                if method == "put"
                                else {}
                            )
                            response = self._request(
                                method,
                                path,
                                **kwargs,
                            )

                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(len(resource_connection.calls), 1)
                    self.assertTrue(auth_connection.closed)
                    self.assertTrue(resource_connection.closed)
                    delete_file.assert_not_called()

    def test_upload_routes_use_authenticated_email_not_form_email(self):
        routes = [
            "/api/upload-note",
            "/api/upload-question-paper",
            "/api/upload-assignment",
        ]
        for path in routes:
            with self.subTest(path=path):
                auth_connection = self._auth_connection()
                upload_connection = FakeConnection()
                verifier, database = self._authed([
                    auth_connection,
                    upload_connection,
                ])
                fields = {
                    "title": "Sample",
                    "description": "Description",
                    "college": "Example College",
                    "department": "Engineering",
                    "semester": "3",
                    "subject": "Computing",
                    "year": "2026",
                    "uploader_email": "spoofed@example.invalid",
                    "pdf": (BytesIO(b"fake pdf"), "sample.pdf"),
                }
                with patch.object(api, "upload_storage_file") as upload_file:
                    with verifier, database:
                        response = self._request(
                            "post",
                            path,
                            content_type="multipart/form-data",
                            data=fields,
                        )

                self.assertEqual(response.status_code, 200)
                insert_call = next(
                    call
                    for call in upload_connection.calls
                    if "INSERT INTO" in call[0]
                )
                self.assertEqual(insert_call[1][-1], self.user["email"])
                self.assertTrue(auth_connection.closed)
                self.assertTrue(upload_connection.closed)
                upload_file.assert_called_once()

    def test_favorite_and_rating_writes_use_authenticated_integer_id(self):
        auth_connection = self._auth_connection()
        favorite_connection = FakeConnection([
            {"id": 5},
            FakeCursor(),
        ])
        verifier, database = self._authed([
            auth_connection,
            favorite_connection,
        ])
        with verifier, database:
            response = self._request(
                "post",
                "/api/favorites",
                json={"user_id": 999999, "note_id": 5},
            )

        self.assertEqual(response.status_code, 201)
        favorite_insert = next(
            call for call in favorite_connection.calls if "INSERT INTO favorites" in call[0]
        )
        self.assertEqual(favorite_insert[1][0], self.user["id"])
        self.assertTrue(auth_connection.closed)
        self.assertTrue(favorite_connection.closed)

        auth_connection = self._auth_connection()
        rating_connection = FakeConnection([
            {"id": 5},
            None,
            FakeCursor(),
        ])
        verifier, database = self._authed([
            auth_connection,
            rating_connection,
        ])
        with verifier, database:
            response = self._request(
                "post",
                "/api/ratings",
                json={"user_id": 999999, "note_id": 5, "rating": 4},
            )

        self.assertEqual(response.status_code, 200)
        rating_insert = next(
            call for call in rating_connection.calls if "INSERT INTO ratings" in call[0]
        )
        self.assertEqual(rating_insert[1][0], self.user["id"])
        self.assertTrue(auth_connection.closed)
        self.assertTrue(rating_connection.closed)

    def test_comment_author_is_taken_from_authenticated_user(self):
        auth_connection = self._auth_connection()
        comment_connection = FakeConnection([
            {"id": 5},
            FakeCursor(row=(123,)),
        ])
        verifier, database = self._authed([
            auth_connection,
            comment_connection,
        ])
        with verifier, database:
            response = self._request(
                "post",
                "/api/comments",
                json={
                    "note_id": 5,
                    "user_email": "spoofed@example.invalid",
                    "user_name": "Spoofed Name",
                    "comment": "A useful comment",
                },
            )

        self.assertEqual(response.status_code, 201)
        insert = next(
            call for call in comment_connection.calls if "INSERT INTO comments" in call[0]
        )
        self.assertEqual(insert[1][1:3], (self.user["email"], self.user["name"]))
        self.assertEqual(response.get_json()["comment"]["user_email"], self.user["email"])
        self.assertEqual(response.get_json()["comment"]["user_name"], self.user["name"])
        self.assertTrue(auth_connection.closed)
        self.assertTrue(comment_connection.closed)

    def test_comment_delete_rejects_another_users_comment(self):
        auth_connection = self._auth_connection()
        comment_connection = FakeConnection([
            {"id": 123, "user_email": "another-user@example.invalid"}
        ])
        verifier, database = self._authed([
            auth_connection,
            comment_connection,
        ])
        with verifier, database:
            response = self._request(
                "delete",
                "/api/comments/123",
                query_string={"user_email": self.user["email"]},
            )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(comment_connection.calls), 1)
        self.assertTrue(auth_connection.closed)
        self.assertTrue(comment_connection.closed)

    def test_public_catalogs_remain_accessible_without_authentication(self):
        for path, table in (
            ("/api/notes", "notes"),
            ("/api/question-papers", "question_papers"),
            ("/api/assignments", "assignments"),
        ):
            with self.subTest(path=path):
                connection = FakeConnection()
                with patch.object(api, "get_db", return_value=connection), patch.object(
                    decorators, "verify_supabase_jwt"
                ) as verify:
                    response = self._request(path=path, method="get", authenticated=False)

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"FROM {table}", connection.calls[0][0])
                self.assertTrue(connection.closed)
                verify.assert_not_called()

    def test_question_paper_catalog_has_one_public_dispatch_route(self):
        question_paper_rules = [
            rule
            for rule in api.app.url_map.iter_rules()
            if rule.rule == "/api/question-papers"
            and "GET" in rule.methods
        ]

        self.assertEqual(len(question_paper_rules), 1)
        self.assertEqual(question_paper_rules[0].endpoint, "get_question_papers")

    def test_uploader_filter_requires_auth_and_uses_authenticated_email(self):
        catalog_paths = (
            "/api/notes",
            "/api/question-papers",
            "/api/assignments",
        )
        for path in catalog_paths:
            with self.subTest(path=path):
                catalog_connection = FakeConnection()
                with patch.object(decorators, "verify_supabase_jwt") as verify, patch.object(
                    api,
                    "get_db",
                    return_value=catalog_connection,
                ):
                    response = self._request(
                        "get",
                        path,
                        authenticated=False,
                        query_string={"uploader_email": "victim@example.invalid"},
                    )
                self.assertEqual(response.status_code, 401)
                verify.assert_not_called()
                catalog_connection.close()

                auth_connection = self._auth_connection()
                catalog_connection = FakeConnection()
                verifier, database = self._authed([
                    auth_connection,
                    catalog_connection,
                ])
                with verifier, database:
                    response = self._request(
                        "get",
                        path,
                        query_string={"uploader_email": "victim@example.invalid"},
                    )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    catalog_connection.calls[0][1],
                    [self.user["email"]],
                )
                self.assertTrue(auth_connection.closed)
                self.assertTrue(catalog_connection.closed)

    def _auth_connection(self):
        return FakeConnection([self.user])


if __name__ == "__main__":
    unittest.main()
