import base64
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import patch

import jwt
import psycopg2
from cryptography.hazmat.primitives.asymmetric import ec
from flask import Flask, g, jsonify

from backend.auth import decorators
from backend.auth import supabase_jwt
from backend.auth.supabase_jwt import (
    SupabaseJWTConfigurationError,
    SupabaseJWTInvalidError,
    validate_supabase_url,
)


class SupabaseURLPolicyTests(unittest.TestCase):
    def test_production_accepts_https_url(self):
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "SUPABASE_ALLOW_HTTP_LOCAL": "true",
        }):
            self.assertEqual(
                validate_supabase_url(
                    "https://project.supabase.co/",
                    environment="production",
                    allow_http_local=True,
                ),
                "https://project.supabase.co",
            )

    def test_production_rejects_http_even_when_development_opt_in_is_set(self):
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "SUPABASE_ALLOW_HTTP_LOCAL": "true",
        }):
            with self.assertRaises(SupabaseJWTConfigurationError):
                validate_supabase_url(
                    "http://localhost:54321",
                    environment="production",
                    allow_http_local=True,
                )

    def test_http_is_rejected_by_default_in_development(self):
        with patch.dict(os.environ, {
            "APP_ENV": "development",
            "SUPABASE_ALLOW_HTTP_LOCAL": "",
        }):
            with self.assertRaises(SupabaseJWTConfigurationError):
                validate_supabase_url(
                    "http://localhost:54321",
                    environment="development",
                    allow_http_local=False,
                )

    def test_explicit_development_opt_in_allows_only_loopback_http(self):
        with patch.dict(os.environ, {
            "APP_ENV": "development",
            "SUPABASE_ALLOW_HTTP_LOCAL": "true",
        }):
            self.assertEqual(
                validate_supabase_url(
                    "http://127.0.0.1:54321",
                    environment="development",
                    allow_http_local=True,
                ),
                "http://127.0.0.1:54321",
            )
            with self.assertRaises(SupabaseJWTConfigurationError):
                validate_supabase_url(
                    "http://localhost.attacker.example",
                    environment="development",
                    allow_http_local=True,
                )

    def test_jwks_endpoint_allows_opted_in_local_http_development(self):
        with patch.dict(os.environ, {
            "APP_ENV": "development",
            "SUPABASE_ALLOW_HTTP_LOCAL": "true",
            "SUPABASE_URL": "http://localhost:54321",
        }):
            self.assertEqual(
                supabase_jwt._get_supabase_endpoints(),
                (
                    "http://localhost:54321/auth/v1/.well-known/jwks.json",
                    "http://localhost:54321/auth/v1",
                ),
            )

    def test_jwt_verifier_rejects_production_http_before_jwks_request(self):
        with (
            patch.dict(os.environ, {
                "APP_ENV": "production",
                "SUPABASE_ALLOW_HTTP_LOCAL": "true",
                "SUPABASE_URL": "http://localhost:54321",
            }),
            patch.object(supabase_jwt, "_get_jwks_client") as get_jwks_client,
        ):
            with self.assertRaises(SupabaseJWTConfigurationError):
                supabase_jwt.verify_supabase_jwt("not-a-token")

        get_jwks_client.assert_not_called()


class SupabaseJWTVerificationTests(unittest.TestCase):
    issuer = "https://project.supabase.co/auth/v1"
    key_id = "test-signing-key"
    subject = "00000000-0000-0000-0000-000000000123"

    @classmethod
    def setUpClass(cls):
        cls.private_key = ec.generate_private_key(ec.SECP256R1())
        cls.wrong_private_key = ec.generate_private_key(ec.SECP256R1())

    def setUp(self):
        self.environment = patch.dict(os.environ, {
            "APP_ENV": "production",
            "SUPABASE_URL": "https://project.supabase.co",
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)
        supabase_jwt._get_jwks_client.cache_clear()
        self.addCleanup(supabase_jwt._get_jwks_client.cache_clear)

    @staticmethod
    def _encode_coordinate(value):
        return base64.urlsafe_b64encode(value.to_bytes(32, "big")).rstrip(b"=").decode("ascii")

    def _jwk(self):
        public_numbers = self.private_key.public_key().public_numbers()
        return {
            "kty": "EC",
            "crv": "P-256",
            "x": self._encode_coordinate(public_numbers.x),
            "y": self._encode_coordinate(public_numbers.y),
            "use": "sig",
            "alg": "ES256",
            "kid": self.key_id,
        }

    def _jwks_response(self):
        response_body = json.dumps({"keys": [self._jwk()]}).encode("utf-8")
        return patch(
            "jwt.jwks_client.urllib.request.urlopen",
            side_effect=lambda *args, **kwargs: BytesIO(response_body),
        )

    def _token(
        self,
        *,
        private_key=None,
        kid=key_id,
        issuer=issuer,
        audience="authenticated",
        expires_at=None,
        algorithm="ES256",
    ):
        payload = {
            "iss": issuer,
            "aud": audience,
            "sub": self.subject,
            "exp": expires_at or datetime.now(timezone.utc) + timedelta(minutes=5),
        }
        headers = {} if kid is None else {"kid": kid}
        signing_key = private_key or self.private_key
        if algorithm == "HS256":
            signing_key = "unit-test-only-hmac-secret"
        return jwt.encode(payload, signing_key, algorithm=algorithm, headers=headers)

    def _assert_invalid(self, token):
        with self._jwks_response():
            with self.assertRaises(SupabaseJWTInvalidError):
                supabase_jwt.verify_supabase_jwt(token)

    def test_valid_es256_jwt_is_accepted_and_uses_supabase_jwks_url(self):
        with self._jwks_response() as open_url:
            claims = supabase_jwt.verify_supabase_jwt(self._token())

        self.assertEqual(claims["sub"], self.subject)
        self.assertEqual(claims["aud"], "authenticated")
        self.assertEqual(
            open_url.call_args.args[0].full_url,
            "https://project.supabase.co/auth/v1/.well-known/jwks.json",
        )

    def test_expired_jwt_is_rejected(self):
        token = self._token(
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        self._assert_invalid(token)

    def test_tampered_jwt_is_rejected(self):
        token = self._token()
        header, payload, signature = token.split(".")
        replacement = "A" if signature[0] != "A" else "B"
        tampered_token = ".".join((header, payload, replacement + signature[1:]))

        self._assert_invalid(tampered_token)

    def test_jwt_signed_with_wrong_private_key_is_rejected(self):
        token = self._token(private_key=self.wrong_private_key)
        self._assert_invalid(token)

    def test_jwt_with_incorrect_issuer_is_rejected(self):
        token = self._token(issuer="https://attacker.example/auth/v1")
        self._assert_invalid(token)

    def test_jwt_with_incorrect_audience_is_rejected(self):
        token = self._token(audience="another-audience")
        self._assert_invalid(token)

    def test_jwt_with_missing_kid_is_rejected_without_fetching_jwks(self):
        token = self._token(kid=None)
        with self._jwks_response() as open_url:
            with self.assertRaises(SupabaseJWTInvalidError):
                supabase_jwt.verify_supabase_jwt(token)

        open_url.assert_not_called()

    def test_jwt_with_unknown_kid_is_rejected(self):
        token = self._token(kid="unknown-signing-key")
        self._assert_invalid(token)

    def test_hs256_jwt_is_rejected_without_fetching_jwks(self):
        token = self._token(algorithm="HS256")
        with self._jwks_response() as open_url:
            with self.assertRaises(SupabaseJWTInvalidError):
                supabase_jwt.verify_supabase_jwt(token)

        open_url.assert_not_called()


class SupabaseAuthDecoratorTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()

        @decorators.require_supabase_auth
        def protected_endpoint():
            return jsonify({
                "user_id": g.authenticated_user["id"],
                "auth_user_id": g.authenticated_user["auth_user_id"],
                "subject": g.supabase_claims["sub"],
            })

        self.app.add_url_rule(
            "/protected",
            view_func=protected_endpoint,
            methods=["GET"],
        )
        self.claims = {
            "sub": "00000000-0000-0000-0000-000000000123",
            "aud": "authenticated",
        }
        self.user = {
            "id": 17,
            "name": "Test User",
            "email": "test@example.invalid",
            "auth_user_id": self.claims["sub"],
        }

    def _connection(self, user=None, execute_error=None):
        cursor = unittest.mock.Mock()
        cursor.fetchone.return_value = user
        connection = unittest.mock.Mock()
        if execute_error is not None:
            connection.execute.side_effect = execute_error
        else:
            connection.execute.return_value = cursor
        return connection

    def test_missing_authorization_header_returns_401(self):
        with (
            patch.object(decorators, "verify_supabase_jwt") as verify,
            patch.object(decorators, "_get_db") as get_db,
        ):
            response = self.client.get("/protected")

        self.assertEqual(response.status_code, 401)
        verify.assert_not_called()
        get_db.assert_not_called()

    def test_invalid_bearer_token_returns_401(self):
        with (
            patch.object(
                decorators,
                "verify_supabase_jwt",
                side_effect=SupabaseJWTInvalidError("invalid token"),
            ) as verify,
            patch.object(decorators, "_get_db") as get_db,
        ):
            response = self.client.get(
                "/protected",
                headers={"Authorization": "Bearer invalid-token"},
            )

        self.assertEqual(response.status_code, 401)
        verify.assert_called_once_with("invalid-token")
        get_db.assert_not_called()

    def test_verified_jwt_with_matching_user_allows_access(self):
        connection = self._connection(self.user)
        with (
            patch.object(decorators, "verify_supabase_jwt", return_value=self.claims),
            patch.object(decorators, "_get_db", return_value=connection),
        ):
            response = self.client.get(
                "/protected",
                headers={"Authorization": "Bearer valid-token"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {
            "user_id": 17,
            "auth_user_id": self.claims["sub"],
            "subject": self.claims["sub"],
        })
        connection.execute.assert_called_once()
        self.assertEqual(
            connection.execute.call_args.args[1],
            (self.claims["sub"],),
        )
        connection.close.assert_called_once()

    def test_missing_auth_mapping_returns_401_and_closes_connection(self):
        connection = self._connection(user=None)
        with (
            patch.object(decorators, "verify_supabase_jwt", return_value=self.claims),
            patch.object(decorators, "_get_db", return_value=connection),
        ):
            response = self.client.get(
                "/protected",
                headers={"Authorization": "Bearer valid-token"},
            )

        self.assertEqual(response.status_code, 401)
        connection.close.assert_called_once()

    def test_database_connection_failure_returns_generic_500(self):
        with (
            patch.object(decorators, "verify_supabase_jwt", return_value=self.claims),
            patch.object(
                decorators,
                "_get_db",
                side_effect=psycopg2.OperationalError("sensitive connection detail"),
            ),
        ):
            response = self.client.get(
                "/protected",
                headers={"Authorization": "Bearer valid-token"},
            )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.get_json(),
            {
                "success": False,
                "message": "Authentication service unavailable",
            },
        )
        self.assertNotIn("sensitive connection detail", response.get_data(as_text=True))

    def test_database_lookup_failure_closes_connection(self):
        connection = self._connection(
            execute_error=psycopg2.OperationalError("sensitive query detail")
        )
        with (
            patch.object(decorators, "verify_supabase_jwt", return_value=self.claims),
            patch.object(decorators, "_get_db", return_value=connection),
        ):
            response = self.client.get(
                "/protected",
                headers={"Authorization": "Bearer valid-token"},
            )

        self.assertEqual(response.status_code, 500)
        self.assertNotIn("sensitive query detail", response.get_data(as_text=True))
        connection.close.assert_called_once()

    def test_identity_comes_only_from_verified_subject(self):
        connection = self._connection(self.user)
        with (
            patch.object(decorators, "verify_supabase_jwt", return_value=self.claims),
            patch.object(decorators, "_get_db", return_value=connection),
        ):
            response = self.client.get(
                "/protected",
                headers={"Authorization": "Bearer valid-token"},
                query_string={
                    "user_id": "999",
                    "email": "attacker@example.invalid",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            connection.execute.call_args.args[1],
            (self.claims["sub"],),
        )
        self.assertEqual(response.get_json()["user_id"], self.user["id"])


if __name__ == "__main__":
    unittest.main()
