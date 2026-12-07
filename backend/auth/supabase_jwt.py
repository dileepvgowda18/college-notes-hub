import ipaddress
import os
from functools import lru_cache
from urllib.parse import urlsplit
from uuid import UUID

import jwt
from jwt.exceptions import (
    PyJWKClientConnectionError,
    PyJWKClientError,
    PyJWKError,
    PyJWKSetError,
)


class SupabaseJWTError(Exception):
    """Base error for safe Supabase JWT verification failures."""


class SupabaseJWTConfigurationError(SupabaseJWTError):
    """Raised when the Supabase URL is missing or invalid."""


class SupabaseJWTInvalidError(SupabaseJWTError):
    """Raised when a token is malformed or fails verification."""


class SupabaseJWTUnavailableError(SupabaseJWTError):
    """Raised when the JWKS endpoint cannot be used."""


def validate_supabase_url(
    supabase_url,
    *,
    environment=None,
    allow_http_local=None,
):
    """Validate the Supabase origin before any request can carry credentials."""
    supabase_url = (
        supabase_url.strip().rstrip("/")
        if isinstance(supabase_url, str)
        else ""
    )
    environment = (
        environment if environment is not None
        else os.getenv("APP_ENV", "production")
    )
    environment = environment.strip().lower()
    if allow_http_local is None:
        allow_http_local = (
            os.getenv("SUPABASE_ALLOW_HTTP_LOCAL", "").strip().lower() == "true"
        )

    try:
        parsed_url = urlsplit(supabase_url)
        hostname = parsed_url.hostname
        parsed_url.port
    except ValueError:
        raise SupabaseJWTConfigurationError(
            "Supabase URL is missing or invalid."
        ) from None

    if (
        not hostname
        or parsed_url.scheme not in ("http", "https")
        or parsed_url.path not in ("", "/")
        or parsed_url.query
        or parsed_url.fragment
        or parsed_url.username
        or parsed_url.password
    ):
        raise SupabaseJWTConfigurationError(
            "Supabase URL is missing or invalid."
        )

    if parsed_url.scheme == "http":
        try:
            is_loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            is_loopback = hostname.lower() == "localhost"
        if (
            environment != "development"
            or not allow_http_local
            or not is_loopback
        ):
            raise SupabaseJWTConfigurationError(
                "Supabase URL must use HTTPS."
            )

    return supabase_url


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url):
    return jwt.PyJWKClient(
        jwks_url,
        cache_keys=False,
        cache_jwk_set=True,
        lifespan=300,
        timeout=5,
    )


def _get_supabase_endpoints():
    supabase_url = validate_supabase_url(os.getenv("SUPABASE_URL", ""))

    return (
        f"{supabase_url}/auth/v1/.well-known/jwks.json",
        f"{supabase_url}/auth/v1",
    )


def verify_supabase_jwt(token: str) -> dict:
    """Verify a Supabase ES256 access token and return its verified claims."""
    if not isinstance(token, str) or not token.strip():
        raise SupabaseJWTInvalidError("Bearer token is missing or invalid.")

    token = token.strip()
    jwks_url, issuer = _get_supabase_endpoints()

    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise SupabaseJWTInvalidError("Bearer token is malformed.") from None

    if header.get("alg") != "ES256" or not header.get("kid"):
        raise SupabaseJWTInvalidError("Bearer token is invalid.")

    try:
        signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
    except (PyJWKClientConnectionError, PyJWKSetError, PyJWKError):
        raise SupabaseJWTUnavailableError(
            "Supabase signing keys are temporarily unavailable."
        ) from None
    except PyJWKClientError:
        raise SupabaseJWTInvalidError("Bearer token is invalid.") from None
    except Exception:
        raise SupabaseJWTUnavailableError(
            "Supabase signing keys are temporarily unavailable."
        ) from None

    try:
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise SupabaseJWTInvalidError("Bearer token has expired.") from None
    except jwt.PyJWTError:
        raise SupabaseJWTInvalidError("Bearer token is invalid.") from None

    subject = claims.get("sub")
    if not isinstance(subject, str):
        raise SupabaseJWTInvalidError("Bearer token subject is invalid.")

    try:
        claims["sub"] = str(UUID(subject))
    except ValueError:
        raise SupabaseJWTInvalidError("Bearer token subject is invalid.") from None

    return claims
