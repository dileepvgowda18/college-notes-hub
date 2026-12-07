import sys
from functools import wraps

import psycopg2
from flask import current_app, g, jsonify, request

from .supabase_jwt import (
    SupabaseJWTConfigurationError,
    SupabaseJWTError,
    SupabaseJWTInvalidError,
    SupabaseJWTUnavailableError,
    verify_supabase_jwt,
)


def _get_db():
    # Resolve the module that created the active Flask app without importing it.
    active_app = current_app._get_current_object()
    app_module = sys.modules.get(active_app.import_name)
    if app_module is None or getattr(app_module, "app", None) is not active_app:
        raise RuntimeError("Active application database provider is unavailable")

    get_db = getattr(app_module, "get_db", None)
    if not callable(get_db):
        raise RuntimeError("Active application database provider is unavailable")
    return get_db()


def require_supabase_auth(view_func):
    """Require a valid Supabase token mapped to an application user."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        authorization = request.headers.get("Authorization", "")
        parts = authorization.strip().split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return jsonify({"success": False, "message": "Authentication required"}), 401

        try:
            claims = verify_supabase_jwt(parts[1])
        except SupabaseJWTError:
            return jsonify({"success": False, "message": "Invalid or unavailable authentication"}), 401

        connection = None
        try:
            connection = _get_db()
            user = connection.execute(
                """
                SELECT id, name, email, auth_user_id
                FROM public.users
                WHERE auth_user_id = %s
                LIMIT 1
                """,
                (claims["sub"],),
            ).fetchone()
        except (psycopg2.Error, RuntimeError):
            return jsonify({"success": False, "message": "Authentication service unavailable"}), 500
        finally:
            if connection is not None:
                connection.close()

        if user is None:
            return jsonify({"success": False, "message": "Account mapping not found"}), 401

        g.authenticated_user = user
        g.supabase_claims = claims
        return view_func(*args, **kwargs)

    return wrapped


def require_supabase_jwt(view_func):
    """Require a valid Supabase token without requiring a legacy user mapping."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        authorization = request.headers.get("Authorization", "")
        parts = authorization.strip().split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return jsonify({"success": False, "message": "Authentication required"}), 401

        try:
            claims = verify_supabase_jwt(parts[1])
        except SupabaseJWTInvalidError:
            return jsonify({"success": False, "message": "Invalid authentication"}), 401
        except (SupabaseJWTConfigurationError, SupabaseJWTUnavailableError):
            return jsonify({"success": False, "message": "Authentication service unavailable"}), 503
        except SupabaseJWTError:
            return jsonify({"success": False, "message": "Invalid authentication"}), 401

        g.supabase_claims = claims
        return view_func(*args, **kwargs)

    return wrapped
