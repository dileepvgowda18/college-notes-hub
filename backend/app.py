import os
import re
import hashlib
import json
import secrets
import smtplib
import threading
import time
import unicodedata
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener
from datetime import datetime
from email.message import EmailMessage
from flask import Flask, g, jsonify, redirect, request, send_file
from flask_cors import CORS
from dotenv import load_dotenv
import psycopg2
from psycopg2 import IntegrityError
from psycopg2.extras import DictCursor
from psycopg2.extensions import connection as PostgreSQLConnection
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

if __package__:
    from .auth.decorators import require_supabase_auth, require_supabase_jwt
    from .auth.supabase_jwt import (
        SupabaseJWTConfigurationError,
        validate_supabase_url,
    )
else:
    from auth.decorators import require_supabase_auth, require_supabase_jwt
    from auth.supabase_jwt import (
        SupabaseJWTConfigurationError,
        validate_supabase_url,
    )

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(__file__)
load_dotenv(os.path.join(BASE_DIR, ".env"))
app.config["DATABASE_URL"] = os.getenv("DATABASE_URL")
app.config["SUPABASE_URL"] = os.getenv("SUPABASE_URL", "").rstrip("/")
app.config["SUPABASE_SERVICE_ROLE_KEY"] = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
app.config["APP_ENV"] = os.getenv("APP_ENV", "production").strip().lower()
app.config["SUPABASE_ALLOW_HTTP_LOCAL"] = (
    os.getenv("SUPABASE_ALLOW_HTTP_LOCAL", "").strip().lower() == "true"
)
app.config["DOCUMENTS_BUCKET"] = os.getenv("SUPABASE_DOCUMENTS_BUCKET", "documents")
app.config["PROFILES_BUCKET"] = os.getenv("SUPABASE_PROFILES_BUCKET", "profiles")
app.config["FRONTEND_URL"] = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
app.config["RESET_TOKEN_MINUTES"] = int(os.getenv("RESET_TOKEN_MINUTES", "45"))

RESET_REQUESTS = {}
RESET_RATE_LIMIT_SECONDS = int(os.getenv("RESET_RATE_LIMIT_SECONDS", "60"))
RESET_RESPONSE = "If an account exists for this email, a password reset link has been sent."
LEGACY_LINK_RATE_LIMIT_SECONDS = 900
LEGACY_LINK_MAX_ATTEMPTS = 5
LEGACY_LINK_MAX_RATE_KEYS = 10000
LEGACY_LINK_ATTEMPTS = {}
LEGACY_LINK_ATTEMPTS_LOCK = threading.Lock()
LEGACY_LINK_AUTH_FAILURE = {
    "success": False,
    "message": "Unable to link account with the provided credentials.",
}


def _log_legacy_link_failure(category):
    app.logger.warning("Legacy account link rejected: category=%s", category)


class SupabaseAuthLookupError(Exception):
    pass


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_supabase_request(auth_request, timeout):
    return build_opener(_NoRedirectHandler()).open(auth_request, timeout=timeout)


EMAIL_ASCII_WHITESPACE = " \t\n\v\f\r"
EMAIL_ASCII_LOWERCASE = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "abcdefghijklmnopqrstuvwxyz",
)
NORMALIZED_EMAIL_SQL = (
    "translate("
    "btrim({column}, ' ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13)), "
    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'"
    ")"
)


def _normalize_email(email):
    if not isinstance(email, str):
        return ""
    return email.strip(EMAIL_ASCII_WHITESPACE).translate(EMAIL_ASCII_LOWERCASE)


def _get_supabase_auth_user(auth_user_id):
    try:
        supabase_url = validate_supabase_url(
            app.config["SUPABASE_URL"],
            environment=app.config["APP_ENV"],
            allow_http_local=False,
        )
    except SupabaseJWTConfigurationError:
        raise SupabaseAuthLookupError(
            "Supabase Auth lookup is unavailable."
        ) from None

    service_key = app.config["SUPABASE_SERVICE_ROLE_KEY"]
    if not supabase_url or not service_key:
        raise SupabaseAuthLookupError("Supabase Auth lookup is unavailable.")

    auth_request = Request(
        f"{supabase_url}/auth/v1/admin/users/{quote(auth_user_id, safe='')}",
        headers={
            "Authorization": f"Bearer {service_key}",
            "apikey": service_key,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with _open_supabase_request(auth_request, timeout=5) as response:
            result = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        raise SupabaseAuthLookupError(
            "Supabase Auth lookup is unavailable."
        ) from None

    if isinstance(result, dict) and isinstance(result.get("user"), dict):
        result = result["user"]
    if not isinstance(result, dict) or result.get("id") != auth_user_id:
        raise SupabaseAuthLookupError("Supabase Auth lookup is unavailable.")
    return result


def _legacy_link_rate_limited():
    key = (request.remote_addr or "unknown", g.supabase_claims["sub"])
    now = time.monotonic()
    with LEGACY_LINK_ATTEMPTS_LOCK:
        expired = [
            attempt_key
            for attempt_key, (started_at, _) in LEGACY_LINK_ATTEMPTS.items()
            if now - started_at >= LEGACY_LINK_RATE_LIMIT_SECONDS
        ]
        for attempt_key in expired:
            del LEGACY_LINK_ATTEMPTS[attempt_key]

        current = LEGACY_LINK_ATTEMPTS.get(key)
        if current is None:
            if len(LEGACY_LINK_ATTEMPTS) >= LEGACY_LINK_MAX_RATE_KEYS:
                return True
            LEGACY_LINK_ATTEMPTS[key] = (now, 1)
            return False

        started_at, attempts = current
        if attempts >= LEGACY_LINK_MAX_ATTEMPTS:
            return True
        LEGACY_LINK_ATTEMPTS[key] = (started_at, attempts + 1)
        return False


class StorageError(Exception):
    pass


def storage_object_path(filename):
    if filename.startswith("profile/"):
        return app.config["PROFILES_BUCKET"], filename[len("profile/"):]
    return app.config["DOCUMENTS_BUCKET"], filename


def storage_endpoint(bucket, filename):
    try:
        base_url = validate_supabase_url(
            app.config["SUPABASE_URL"],
            environment=app.config["APP_ENV"],
            allow_http_local=False,
        )
    except SupabaseJWTConfigurationError:
        raise StorageError("Supabase Storage is unavailable.") from None
    service_key = app.config["SUPABASE_SERVICE_ROLE_KEY"]
    if not base_url or not service_key:
        raise StorageError("Supabase Storage is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
    return f"{base_url}/storage/v1/object/{quote(bucket, safe='')}/{quote(filename, safe='/')}"

def storage_request(method, bucket, filename=None, body=None, content_type=None):
    try:
        base_url = validate_supabase_url(
            app.config["SUPABASE_URL"],
            environment=app.config["APP_ENV"],
            allow_http_local=False,
        )
    except SupabaseJWTConfigurationError:
        raise StorageError("Supabase Storage is unavailable.") from None

    headers = {
        "Authorization": f"Bearer {app.config['SUPABASE_SERVICE_ROLE_KEY']}",
        "apikey": app.config["SUPABASE_SERVICE_ROLE_KEY"],
    }

    if content_type:
        headers["Content-Type"] = content_type

    if filename is None:
        url = f"{base_url}/storage/v1/object/{quote(bucket, safe='')}"
    else:
        url = storage_endpoint(bucket, filename)

    request = Request(
        url,
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with _open_supabase_request(request, timeout=30) as response:
            return response.read()

    except HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")

        if error.code == 404:
            raise StorageError(
                f"Supabase Storage object or bucket was not found. "
                f"Details: {error_body}"
            ) from error

        raise StorageError(
            f"Supabase Storage request failed with status {error.code}. "
            f"Details: {error_body}"
        ) from error

    except URLError as error:
        raise StorageError(
            f"Unable to reach Supabase Storage: {error}"
        ) from error


def upload_storage_file(pdf_file, filename):
    bucket, object_path = storage_object_path(filename)
    storage_request(
        "POST",
        bucket,
        object_path,
        body=pdf_file.read(),
        content_type="application/pdf",
    )


def delete_storage_file(filename):
    bucket, object_path = storage_object_path(filename)

    storage_request(
        "DELETE",
        bucket,
        body=json.dumps({
            "prefixes": [object_path]
        }).encode("utf-8"),
        content_type="application/json",
    )


def public_storage_url(filename):
    bucket, object_path = storage_object_path(filename)
    base_url = app.config["SUPABASE_URL"]
    if not base_url:
        raise StorageError("Supabase Storage is not configured. Set SUPABASE_URL.")
    return f"{base_url}/storage/v1/object/public/{quote(bucket, safe='')}/{quote(object_path, safe='/')}"


class DatabaseConnection(PostgreSQLConnection):
    """Keep the existing connection.execute API while using psycopg2 cursors."""

    def execute(self, query, params=None):
        cursor = self.cursor()
        cursor.execute(query, params)
        return cursor

    def executemany(self, query, params_list):
        cursor = self.cursor()
        cursor.executemany(query, params_list)
        return cursor


def get_db():
    database_url = app.config["DATABASE_URL"]
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is required")
    return psycopg2.connect(
        database_url,
        connection_factory=DatabaseConnection,
        cursor_factory=DictCursor,
    )


def _email_matches_owner(owner_email, authenticated_user):
    authenticated_email = authenticated_user["email"]
    return (
        isinstance(owner_email, str)
        and isinstance(authenticated_email, str)
        and _normalize_email(owner_email) == _normalize_email(authenticated_email)
    )


def hash_reset_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def send_reset_email(email, reset_url):
    host = os.getenv("MAIL_SERVER")
    username = os.getenv("MAIL_USERNAME")
    password = os.getenv("MAIL_PASSWORD")
    if not host or not username or not password:
        return False

    message = EmailMessage()
    message["Subject"] = "Reset your College Notes Hub password"
    message["From"] = os.getenv("MAIL_FROM", username)
    message["To"] = email
    message.set_content(
        "Use this link to reset your College Notes Hub password. "
        f"The link expires in {app.config['RESET_TOKEN_MINUTES']} minutes.\n\n{reset_url}"
    )
    port = int(os.getenv("MAIL_PORT", "587"))
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        if os.getenv("MAIL_USE_TLS", "true").lower() == "true":
            smtp.starttls()
        smtp.login(username, password)
        smtp.send_message(message)
    return True

KARNATAKA_ENGINEERING_COLLEGES = [
    ("B.M.S. College of Engineering", "Bengaluru", "VTU"),
    ("Bangalore Institute of Technology", "Bengaluru", "VTU"),
    ("BMS Institute of Technology and Management", "Bengaluru", "VTU"),
    ("CMR Institute of Technology", "Bengaluru", "VTU"),
    ("Dayananda Sagar College of Engineering", "Bengaluru", "VTU"),
    ("KLE Technological University", "Hubballi", "KLE Technological University"),
    ("M.S. Ramaiah Institute of Technology", "Bengaluru", "VTU"),
    ("National Institute of Engineering", "Mysuru", "VTU"),
    ("Nitte Meenakshi Institute of Technology", "Bengaluru", "VTU"),
    ("R. V. College of Engineering", "Bengaluru", "VTU"),
    ("Siddaganga Institute of Technology", "Tumakuru", "VTU"),
    ("University Visvesvaraya College of Engineering", "Bengaluru", "Bengaluru City University"),
    ("JSS Science and Technology University", "Mysuru", "JSS Science and Technology University"),
    ("Karnataka Institute of Technology", "Hubballi", "VTU"),
    ("SDM College of Engineering and Technology", "Dharwad", "VTU"),
    ("Acharya Institute of Technology", "Bengaluru", "VTU"),
    ("ACS College of Engineering", "Bengaluru", "VTU"),
    ("B.N.M. Institute of Technology", "Bengaluru", "VTU"),
    ("Brindavan College of Engineering", "Bengaluru", "VTU"),
    ("Cambridge Institute of Technology", "Bengaluru", "VTU"),
    ("Dr. Ambedkar Institute of Technology", "Bengaluru", "VTU"),
    ("East West Institute of Technology", "Bengaluru", "VTU"),
    ("HKBK College of Engineering", "Bengaluru", "VTU"),
    ("Jain College of Engineering", "Belagavi", "VTU"),
    ("KNS Institute of Technology", "Bengaluru", "VTU"),
    ("M.V.J. College of Engineering", "Bengaluru", "VTU"),
    ("New Horizon College of Engineering", "Bengaluru", "VTU"),
    ("RNS Institute of Technology", "Bengaluru", "VTU"),
    ("Sir M. Visvesvaraya Institute of Technology", "Bengaluru", "VTU"),
    ("Sri Venkateshwara College of Engineering", "Bengaluru", "VTU"),
    ("Bangalore Technological Institute", "Bengaluru", "VTU"),
    ("Bapuji Institute of Engineering and Technology", "Davanagere", "VTU"),
    ("Basaveshwar Engineering College", "Bagalkot", "VTU"),
    ("Belagavi Institute of Technology", "Belagavi", "VTU"),
    ("KLS Gogte Institute of Technology", "Belagavi", "VTU"),
    ("Maratha Mandal Engineering College", "Belagavi", "VTU"),
    ("S. G. Balekundri Institute of Technology", "Belagavi", "VTU"),
    ("Angadi Institute of Technology and Management", "Belagavi", "VTU"),
    ("Appa Institute of Engineering and Technology", "Kalaburagi", "VTU"),
    ("Guru Nanak Dev Engineering College", "Kalaburagi", "VTU"),
    ("Khaja Bandanawaz Institute of Technology", "Kalaburagi", "VTU"),
    ("Poojya Doddappa Appa College of Engineering", "Kalaburagi", "VTU"),
    ("Government Engineering College, Raichur", "Raichur", "VTU"),
    ("ATME College of Engineering", "Mysuru", "VTU"),
    ("GSSS Institute of Engineering and Technology for Women", "Mysuru", "VTU"),
    ("Maharaja Institute of Technology Mysore", "Mysuru", "VTU"),
    ("Mysuru Royal Institute of Technology", "Mysuru", "VTU"),
    ("Vidyavardhaka College of Engineering", "Mysuru", "VTU"),
    ("Government Engineering College, Hassan", "Hassan", "VTU"),
    ("Government Engineering College, Haveri", "Haveri", "VTU"),
    ("KLE Institute of Technology", "Hubballi", "VTU"),
    ("M. S. Ramaiah University of Applied Sciences", "Bengaluru", "M. S. Ramaiah University of Applied Sciences"),
    ("PES University", "Bengaluru", "PES University"),
    ("Dayananda Sagar University", "Bengaluru", "Dayananda Sagar University"),
    ("Presidency University", "Bengaluru", "Presidency University"),
    ("Reva University", "Bengaluru", "Reva University"),
    ("Christ University Faculty of Engineering", "Bengaluru", "Christ University"),
]


def init_db():
    conn = get_db()
    try:
        conn.execute("SELECT 1 FROM users LIMIT 0")
    finally:
        conn.close()


init_db()

@app.route("/")
def home():
    return jsonify({
        "message": "Backend connected successfully!"
    })

@app.route("/api/storage-config", methods=["GET"])
def get_storage_config():
    return jsonify({
        "supabase_url_configured": bool(app.config["SUPABASE_URL"]),
        "service_role_key_configured": bool(app.config["SUPABASE_SERVICE_ROLE_KEY"]),
        "documents_bucket": app.config["DOCUMENTS_BUCKET"],
        "profiles_bucket": app.config["PROFILES_BUCKET"],
    })

@app.route("/api/stats", methods=["GET"])
def get_stats():
    conn = get_db()
    try:
        students = conn.execute(
            "SELECT COUNT(*) FROM users WHERE is_verified = 1"
        ).fetchone()[0]
        notes = conn.execute(
            """
            SELECT COUNT(*) FROM notes
            WHERE status = 'approved' AND deleted_at IS NULL
            """
        ).fetchone()[0]
        subjects = conn.execute(
            """
            SELECT COUNT(DISTINCT lower(trim(subject))) FROM notes
            WHERE status = 'approved' AND deleted_at IS NULL
              AND trim(subject) <> ''
            """
        ).fetchone()[0]
        colleges = conn.execute(
            """
            SELECT COUNT(DISTINCT lower(trim(college))) FROM (
                SELECT college FROM users
                WHERE is_verified = 1 AND college IS NOT NULL AND trim(college) <> ''
                UNION ALL
                SELECT college FROM notes
                WHERE status = 'approved' AND deleted_at IS NULL
                  AND college IS NOT NULL AND trim(college) <> ''
            )
            """
        ).fetchone()[0]
        return jsonify({
            "students": int(students),
            "notes": int(notes),
            "subjects": int(subjects),
            "colleges": int(colleges),
        })
    finally:
        conn.close()

@app.route("/api/colleges", methods=["GET"])
def get_colleges():
    search = request.args.get("search", "").strip()
    district = request.args.get("district", "").strip()
    conn = get_db()
    
    query = "SELECT id, name, district, university, state FROM colleges WHERE state = 'Karnataka'"
    params = []
    if search:
        query += " AND name ILIKE %s"
        params.append(f"%{search}%")
    if district:
        query += " AND district = %s"
        params.append(district)
    query += " ORDER BY LOWER(name) LIMIT 50"

    colleges = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(college) for college in colleges])

def _get_notes(uploader_email=None):
    conn = get_db()

    query = "SELECT id, title, description, college, department, semester, subject, filename, upload_date, uploader_email, view_count, download_count FROM notes"
    params = []
    if uploader_email is not None:
        query += f" WHERE {NORMALIZED_EMAIL_SQL.format(column='uploader_email')} = %s"
        params.append(uploader_email)
    query += " ORDER BY id DESC"

    notes = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify([dict(note) for note in notes])


@require_supabase_auth
def _get_my_notes():
    return _get_notes(g.authenticated_user["email"])


@app.route("/api/notes", methods=["GET"])
def get_notes():
    if "uploader_email" in request.args:
        return _get_my_notes()
    return _get_notes()


@app.route("/api/trending", methods=["GET"])
def get_trending():
    conn = get_db()
    
    query = """
        SELECT
            n.id,
            n.title,
            n.description,
            n.subject,
            n.college,
            n.department,
            n.semester,
            n.filename,
            n.upload_date,
            n.uploader_email,
            n.view_count,
            COALESCE(n.download_count, 0) AS download_count,
            COALESCE(r.avg_rating, 0) AS average_rating,
            COALESCE(r.rating_count, 0) AS total_ratings,
            COALESCE(f.favorite_count, 0) AS total_favorites,
            ((n.view_count * 1) + (COALESCE(n.download_count, 0) * 2) + (COALESCE(r.avg_rating, 0) * 10) + (COALESCE(f.favorite_count, 0) * 5)) AS popularity_score
        FROM notes n
        LEFT JOIN (
            SELECT note_id, AVG(rating) AS avg_rating, COUNT(*) AS rating_count
            FROM ratings
            GROUP BY note_id
        ) r ON r.note_id = n.id
        LEFT JOIN (
            SELECT note_id, COUNT(*) AS favorite_count
            FROM favorites
            GROUP BY note_id
        ) f ON f.note_id = n.id
        ORDER BY popularity_score DESC
        LIMIT 10
    """

    rows = conn.execute(query).fetchall()
    conn.close()
    return jsonify({"success": True, "notes": [dict(row) for row in rows]})

def _get_question_papers(uploader_email=None):
    conn = get_db()

    query = "SELECT id, title, description, college, department, semester, subject, year, filename, upload_date, uploader_email, download_count, view_count FROM question_papers"
    params = []
    if uploader_email is not None:
        query += f" WHERE {NORMALIZED_EMAIL_SQL.format(column='uploader_email')} = %s"
        params.append(uploader_email)
    query += " ORDER BY id DESC"

    papers = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify([dict(paper) for paper in papers])


@require_supabase_auth
def _get_my_question_papers():
    return _get_question_papers(g.authenticated_user["email"])


@app.route("/api/question-papers", methods=["GET"])
def get_question_papers():
    if "uploader_email" in request.args:
        return _get_my_question_papers()
    return _get_question_papers()


def _get_assignments(uploader_email=None):
    conn = get_db()
    query = "SELECT id, title, description, college, department, semester, subject, year, filename, upload_date, uploader_email, view_count, download_count FROM assignments"
    params = []
    if uploader_email is not None:
        query += f" WHERE {NORMALIZED_EMAIL_SQL.format(column='uploader_email')} = %s"
        params.append(uploader_email)
    query += " ORDER BY id DESC"
    assignments = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(assignment) for assignment in assignments])


@require_supabase_auth
def _get_my_assignments():
    return _get_assignments(g.authenticated_user["email"])


@app.route("/api/assignments", methods=["GET"])
def get_assignments():
    if "uploader_email" in request.args:
        return _get_my_assignments()
    return _get_assignments()


@app.route("/api/upload-assignment", methods=["POST"])
@require_supabase_auth
def upload_assignment():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    college = request.form.get("college", "").strip()
    department = request.form.get("department", "").strip()
    semester = request.form.get("semester", "").strip()
    subject = request.form.get("subject", "").strip()
    year = request.form.get("year", "").strip()
    uploader_email = g.authenticated_user["email"]
    pdf_file = request.files.get("pdf")

    if not all([title, description, college, department, semester, subject, year]) or pdf_file is None:
        return jsonify({"success": False, "message": "All fields are required"}), 400
    if pdf_file.filename == "":
        return jsonify({"success": False, "message": "No file selected"}), 400
    if not pdf_file.filename.lower().endswith(".pdf"):
        return jsonify({"success": False, "message": "Only PDF files are allowed"}), 400

    original_name = pdf_file.filename
    name, ext = os.path.splitext(original_name)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    stored_filename = f"{secure_filename(name)}_{timestamp}{ext}" if ext else f"{secure_filename(name)}_{timestamp}"
    try:
        upload_storage_file(pdf_file, stored_filename)
    except StorageError as error:
        return jsonify({"success": False, "message": str(error)}), 503

    conn = get_db()
    conn.execute(
        """
        INSERT INTO assignments (title, description, college, department, semester, subject, year, filename, upload_date, uploader_email)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (title, description, college, department, semester, subject, year, stored_filename, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), uploader_email),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Assignment uploaded successfully"})


@app.route("/api/assignments/<int:assignment_id>", methods=["PUT"])
@require_supabase_auth
def update_assignment(assignment_id):
    data = request.get_json(silent=True) or {}
    fields = [data.get(key, "").strip() for key in ("title", "description", "college", "department", "semester", "subject", "year")]
    if not all(fields):
        return jsonify({"success": False, "message": "All fields are required"}), 400

    conn = get_db()
    assignment = conn.execute("SELECT uploader_email FROM assignments WHERE id = %s FOR UPDATE", (assignment_id,)).fetchone()
    if assignment is None:
        conn.close()
        return jsonify({"success": False, "message": "Assignment not found"}), 404
    if not _email_matches_owner(assignment["uploader_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403
    conn.execute(
        "UPDATE assignments SET title = %s, description = %s, college = %s, department = %s, semester = %s, subject = %s, year = %s WHERE id = %s",
        (*fields, assignment_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Assignment updated successfully"})


@app.route("/api/assignments/<int:assignment_id>", methods=["DELETE"])
@require_supabase_auth
def delete_assignment(assignment_id):
    conn = get_db()
    assignment = conn.execute("SELECT filename, uploader_email FROM assignments WHERE id = %s FOR UPDATE", (assignment_id,)).fetchone()
    if assignment is None:
        conn.close()
        return jsonify({"success": False, "message": "Assignment not found"}), 404
    if not _email_matches_owner(assignment["uploader_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403
    try:
        delete_storage_file(assignment["filename"])
    except StorageError as error:
        conn.close()
        return jsonify({"success": False, "message": str(error)}), 503
    conn.execute("DELETE FROM assignments WHERE id = %s", (assignment_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Assignment deleted successfully"})


def update_assignment_count(assignment_id, field):
    conn = get_db()
    cursor = conn.execute(f"UPDATE assignments SET {field} = {field} + 1 WHERE id = %s", (assignment_id,))
    if cursor.rowcount == 0:
        conn.close()
        return None
    count = conn.execute(f"SELECT {field} FROM assignments WHERE id = %s", (assignment_id,)).fetchone()[0]
    conn.commit()
    conn.close()
    return count


@app.route("/api/assignments/<int:assignment_id>/view", methods=["POST"])
def view_assignment(assignment_id):
    count = update_assignment_count(assignment_id, "view_count")
    if count is None:
        return jsonify({"success": False, "message": "Assignment not found"}), 404
    return jsonify({"success": True, "view_count": count})


@app.route("/api/assignments/<int:assignment_id>/download", methods=["POST"])
def download_assignment(assignment_id):
    count = update_assignment_count(assignment_id, "download_count")
    if count is None:
        return jsonify({"success": False, "message": "Assignment not found"}), 404
    return jsonify({"success": True, "download_count": count})


@app.route("/api/upload-question-paper", methods=["POST"])
@require_supabase_auth
def upload_question_paper():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    college = request.form.get("college", "").strip()
    department = request.form.get("department", "").strip()
    semester = request.form.get("semester", "").strip()
    subject = request.form.get("subject", "").strip()
    year = request.form.get("year", "").strip()
    pdf_file = request.files.get("pdf")

    if not all([title, description, college, department, semester, subject, year]) or pdf_file is None:
        return jsonify({"success": False, "message": "All fields are required"}), 400

    if pdf_file.filename == "":
        return jsonify({"success": False, "message": "No file selected"}), 400

    if not pdf_file.filename.lower().endswith(".pdf"):
        return jsonify({"success": False, "message": "Only PDF files are allowed"}), 400

    original_name = pdf_file.filename
    name, ext = os.path.splitext(original_name)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    stored_filename = f"{secure_filename(name)}_{timestamp}{ext}" if ext else f"{secure_filename(name)}_{timestamp}"
    try:
        upload_storage_file(pdf_file, stored_filename)
    except StorageError as error:
        return jsonify({"success": False, "message": str(error)}), 503

    conn = get_db()
    uploader_email = g.authenticated_user["email"]
    conn.execute(
        """
        INSERT INTO question_papers (title, description, college, department, semester, subject, year, filename, upload_date, uploader_email)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            title,
            description,
            college,
            department,
            semester,
            subject,
            year,
            stored_filename,
            datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            uploader_email,
        ),
    )
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Question paper uploaded successfully"})


@app.route("/api/upload-note", methods=["POST"])
@require_supabase_auth
def upload_note():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    college = request.form.get("college", "").strip()
    department = request.form.get("department", "").strip()
    semester = request.form.get("semester", "").strip()
    subject = request.form.get("subject", "").strip()
    pdf_file = request.files.get("pdf")

    if not all([title, description, college, department, semester, subject]) or pdf_file is None:
        return jsonify({
            "success": False,
            "message": "All fields are required"
        }), 400

    if pdf_file.filename == "":
        return jsonify({
            "success": False,
            "message": "No file selected"
        }), 400

    if not pdf_file.filename.lower().endswith(".pdf"):
        return jsonify({
            "success": False,
            "message": "Only PDF files are allowed"
        }), 400

    original_name = pdf_file.filename
    name, ext = os.path.splitext(original_name)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    stored_filename = f"{secure_filename(name)}_{timestamp}{ext}" if ext else f"{secure_filename(name)}_{timestamp}"
    try:
        upload_storage_file(pdf_file, stored_filename)
    except StorageError as error:
        return jsonify({"success": False, "message": str(error)}), 503

    conn = get_db()
    uploader_email = g.authenticated_user["email"]

    conn.execute(
        """
        INSERT INTO notes (title, description, college, department, semester, subject, filename, upload_date, uploader_email)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            title,
            description,
            college,
            department,
            semester,
            subject,
            stored_filename,
            datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            uploader_email,
        ),
    )
    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Note uploaded successfully"
    })


MAX_NAME_LENGTH = 200
_ALLOWED_NAME_PUNCTUATION = {" ", "-", "\u2010", "'", "\u2019"}


def validate_name(raw_name):
    """Trim and validate a user's full name. Returns `(trimmed_name, error_message)`."""
    if not isinstance(raw_name, str):
        return "", "Full name is required."

    trimmed = raw_name.strip()
    if not trimmed:
        return "", "Full name is required."

    if len(trimmed) > MAX_NAME_LENGTH:
        return trimmed, f"Full name must be {MAX_NAME_LENGTH} characters or fewer."

    if any(ch.isdigit() for ch in trimmed):
        return trimmed, "Name can't contain numbers."

    has_letter = False
    for ch in trimmed:
        category = unicodedata.category(ch)
        if category.startswith("L"):
            has_letter = True
        elif category.startswith("M") or ch in _ALLOWED_NAME_PUNCTUATION:
            continue
        else:
            return trimmed, "Name can only contain letters, spaces, hyphens, and apostrophes."

    if not has_letter:
        return trimmed, "Name must contain at least one letter."

    return trimmed, ""


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name, name_error = validate_name(data.get("name"))
    email = _normalize_email(data.get("email", ""))
    college = data.get("college", "").strip() if isinstance(data.get("college"), str) else ""
    department = data.get("department", "").strip() if isinstance(data.get("department"), str) else ""
    semester = data.get("semester", "").strip() if isinstance(data.get("semester"), str) else ""
    password = data.get("password", "") if isinstance(data.get("password"), str) else ""

    if name_error:
        if not name and (not email or not password):
            return jsonify({"success": False, "message": "Name, email and password are required"}), 400
        return jsonify({"success": False, "message": name_error}), 400

    if not email or not password:
        return jsonify({"success": False, "message": "Name, email and password are required"}), 400

    conn = None
    try:
        conn = get_db()
        existing = conn.execute(
            f"SELECT id FROM public.users WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s LIMIT 1",
            (email,),
        ).fetchone()
        if existing:
            return jsonify({"success": False, "message": "Email already registered"}), 400

        password_hash = generate_password_hash(password)
        created_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            """
            INSERT INTO public.users (name, email, password_hash, created_at, college, department, semester, is_verified)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 1)
            """,
            (name, email, password_hash, created_at, college or None, department or None, semester or None),
        )
        conn.commit()
    except psycopg2.IntegrityError:
        if conn is not None:
            conn.rollback()
        return jsonify({"success": False, "message": "Email already registered"}), 400
    except (psycopg2.Error, RuntimeError):
        if conn is not None:
            conn.rollback()
        return jsonify({"success": False, "message": "Registration is temporarily unavailable"}), 500
    finally:
        if conn is not None:
            conn.close()

    return jsonify({"success": True, "message": "Account created successfully"}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email", ""))
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"success": False, "message": "Email and password are required"}), 400

    conn = get_db()
    user = conn.execute(
        f"SELECT id, name, email, password_hash, password_auth_enabled "
        f"FROM public.users WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s",
        (email,),
    ).fetchone()
    conn.close()

    if user is None:
        return jsonify({"success": False, "message": "Invalid email or password"}), 401

    if not user["password_auth_enabled"]:
        return jsonify({"success": False, "message": "Invalid email or password"}), 401

    if not check_password_hash(user["password_hash"], password):
        return jsonify({"success": False, "message": "Invalid email or password"}), 401

    return jsonify({"success": True, "id": user["id"], "name": user["name"], "email": user["email"]})


@app.route("/api/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = _normalize_email(data.get("email", ""))
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return jsonify({"success": False, "message": "Please enter a valid email address."}), 400

    mail_configured = all(os.getenv(name) for name in ("MAIL_SERVER", "MAIL_USERNAME", "MAIL_PASSWORD"))
    if not mail_configured:
        return jsonify({"success": False, "message": "Password reset service is temporarily unavailable."}), 503

    now = datetime.utcnow().timestamp()
    client_key = f"{request.remote_addr or 'unknown'}:{hashlib.sha256(email.encode('utf-8')).hexdigest()}"
    if now - RESET_REQUESTS.get(client_key, 0) < RESET_RATE_LIMIT_SECONDS:
        return jsonify({"success": True, "message": RESET_RESPONSE})
    RESET_REQUESTS[client_key] = now

    conn = get_db()
    user = conn.execute(
        f"SELECT id, password_auth_enabled FROM public.users "
        f"WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s",
        (email,),
    ).fetchone()
    if user is None or not user["password_auth_enabled"]:
        conn.close()
        return jsonify({"success": True, "message": RESET_RESPONSE})

    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_reset_token(raw_token)
    expires_at = datetime.utcnow().timestamp() + app.config["RESET_TOKEN_MINUTES"] * 60
    conn.execute(
        "UPDATE users SET reset_token_hash = %s, reset_token_expires_at = %s WHERE id = %s",
        (token_hash, str(expires_at), user["id"]),
    )
    conn.commit()
    conn.close()

    reset_url = f"{app.config['FRONTEND_URL']}/reset-password?token={raw_token}"
    try:
        delivered = send_reset_email(email, reset_url)
    except (OSError, smtplib.SMTPException):
        delivered = False

    response = {"success": True, "message": RESET_RESPONSE}
    if not delivered:
        return jsonify({"success": False, "message": "Password reset service is temporarily unavailable."}), 503
    return jsonify(response)


@app.route("/api/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    token = (data.get("token", "") or "").strip()
    password = data.get("password", "") or ""
    if not token:
        return jsonify({"success": False, "code": "invalid", "message": "Invalid reset link"}), 400
    if len(password) < 8:
        return jsonify({"success": False, "code": "weak_password", "message": "Password must be at least 8 characters."}), 400

    conn = get_db()
    user = conn.execute(
        "SELECT id, reset_token_hash, reset_token_expires_at, password_auth_enabled "
        "FROM public.users WHERE reset_token_hash = %s",
        (hash_reset_token(token),),
    ).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "code": "invalid", "message": "Invalid reset link"}), 400

    if not user["password_auth_enabled"]:
        conn.close()
        return jsonify({"success": False, "code": "invalid", "message": "Invalid reset link"}), 400

    try:
        expired = float(user["reset_token_expires_at"] or 0) < datetime.utcnow().timestamp()
    except (TypeError, ValueError):
        expired = True
    if expired:
        conn.close()
        return jsonify({"success": False, "code": "expired", "message": "Reset link expired"}), 400

    conn.execute(
        "UPDATE users SET password_hash = %s, reset_token_hash = NULL, reset_token_expires_at = NULL WHERE id = %s",
        (generate_password_hash(password), user["id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Password reset successful"})


def _validate_bootstrap_profile(data):
    allowed_fields = {"name", "college", "department", "semester"}
    default_error = "Only a valid name, college, department, and semester may be provided."
    if not isinstance(data, dict) or set(data) - allowed_fields or "name" not in data:
        return None, default_error

    name, name_error = validate_name(data.get("name"))
    if name_error:
        return None, name_error

    profile = {"name": name}
    limits = {"college": 200, "department": 120, "semester": 32}
    for field, limit in limits.items():
        value = data.get(field, "")
        if not isinstance(value, str):
            return None, default_error
        value = value.strip()
        if len(value) > limit:
            return None, default_error
        profile[field] = value or None
    return profile, ""


def _bootstrap_conflict():
    return jsonify({
        "success": False,
        "message": "Account cannot be created. If you have an existing account, use account linking.",
    }), 409


@app.route("/api/auth/bootstrap", methods=["POST"])
@require_supabase_jwt
def bootstrap_supabase_user():
    profile, profile_error = _validate_bootstrap_profile(request.get_json(silent=True))
    if profile is None:
        return jsonify({
            "success": False,
            "message": profile_error,
        }), 400

    auth_user_id = g.supabase_claims["sub"]
    try:
        auth_user = _get_supabase_auth_user(auth_user_id)
    except SupabaseAuthLookupError:
        return jsonify({
            "success": False,
            "message": "Account verification is temporarily unavailable.",
        }), 503

    email = _normalize_email(auth_user.get("email"))
    if (
        auth_user.get("id") != auth_user_id
        or not email
        or not auth_user.get("email_confirmed_at")
    ):
        return jsonify({
            "success": False,
            "message": "A confirmed Supabase email is required.",
        }), 401

    connection = None
    try:
        connection = get_db()
        mapped_user = connection.execute(
            """
            SELECT id, email
            FROM public.users
            WHERE auth_user_id = %s
            LIMIT 1
            FOR UPDATE
            """,
            (auth_user_id,),
        ).fetchone()

        if mapped_user is not None:
            if _normalize_email(mapped_user["email"]) == email:
                application_user_id = mapped_user["id"]
                connection.rollback()
                return jsonify({
                    "success": True,
                    "already_bootstrapped": True,
                    "application_user_id": application_user_id,
                })
            connection.rollback()
            return _bootstrap_conflict()

        email_owner = connection.execute(
            f"""
            SELECT id
            FROM public.users
            WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s
            LIMIT 1
            FOR UPDATE
            """,
            (email,),
        ).fetchone()
        if email_owner is not None:
            connection.rollback()
            return _bootstrap_conflict()

        generated_secret = secrets.token_urlsafe(48)
        password_hash = generate_password_hash(generated_secret)
        created_at = datetime.utcnow()
        inserted_user = connection.execute(
            """
            INSERT INTO public.users (
                name, email, password_hash, created_at, college, department,
                semester, is_verified, auth_user_id, password_auth_enabled
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, 1, %s, FALSE)
            RETURNING id
            """,
            (
                profile["name"],
                email,
                password_hash,
                created_at,
                profile["college"],
                profile["department"],
                profile["semester"],
                auth_user_id,
            ),
        ).fetchone()
        if inserted_user is None:
            connection.rollback()
            return jsonify({
                "success": False,
                "message": "Account bootstrap is temporarily unavailable.",
            }), 500

        connection.commit()
        return jsonify({
            "success": True,
            "already_bootstrapped": False,
            "application_user_id": inserted_user["id"],
        }), 201
    except psycopg2.IntegrityError as error:
        if connection is not None:
            connection.rollback()
        constraint_name = getattr(getattr(error, "diag", None), "constraint_name", None)
        if constraint_name == "users_auth_user_id_key":
            try:
                existing_user = connection.execute(
                    """
                    SELECT id, email
                    FROM public.users
                    WHERE auth_user_id = %s
                    LIMIT 1
                    """,
                    (auth_user_id,),
                ).fetchone()
                connection.rollback()
            except (psycopg2.Error, RuntimeError):
                return jsonify({
                    "success": False,
                    "message": "Account bootstrap is temporarily unavailable.",
                }), 500
            if (
                existing_user is not None
                and _normalize_email(existing_user["email"]) == email
            ):
                return jsonify({
                    "success": True,
                    "already_bootstrapped": True,
                    "application_user_id": existing_user["id"],
                })
            return _bootstrap_conflict()
        if constraint_name == "users_normalized_email_key":
            return _bootstrap_conflict()
        return jsonify({
            "success": False,
            "message": "Account bootstrap is temporarily unavailable.",
        }), 500
    except (psycopg2.Error, RuntimeError):
        if connection is not None:
            connection.rollback()
        return jsonify({
            "success": False,
            "message": "Account bootstrap is temporarily unavailable.",
        }), 500
    except Exception:
        if connection is not None:
            connection.rollback()
        return jsonify({
            "success": False,
            "message": "Account bootstrap is temporarily unavailable.",
        }), 500
    finally:
        if connection is not None:
            connection.close()


@app.route("/api/auth/link-legacy", methods=["POST"])
@require_supabase_jwt
def link_legacy_account():
    if _legacy_link_rate_limited():
        return jsonify({
            "success": False,
            "message": "Too many account-linking attempts. Try again later.",
        }), 429

    data = request.get_json(silent=True)
    if (
        not isinstance(data, dict)
        or set(data) != {"legacy_email", "password"}
        or not isinstance(data["legacy_email"], str)
        or not isinstance(data["password"], str)
    ):
        return jsonify({
            "success": False,
            "message": "legacy_email and password are required.",
        }), 400

    legacy_email = _normalize_email(data["legacy_email"])
    password = data["password"]
    if (
        not legacy_email
        or len(legacy_email) > 320
        or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", legacy_email)
        or not password
        or len(password) > 1024
    ):
        return jsonify({
            "success": False,
            "message": "legacy_email and password are required.",
        }), 400

    auth_user_id = g.supabase_claims["sub"]
    try:
        supabase_user = _get_supabase_auth_user(auth_user_id)
    except SupabaseAuthLookupError:
        return jsonify({
            "success": False,
            "message": "Account linking is temporarily unavailable.",
        }), 503

    supabase_email = _normalize_email(supabase_user.get("email"))
    if not supabase_user.get("email_confirmed_at"):
        _log_legacy_link_failure("supabase_email_unconfirmed")
        return jsonify(LEGACY_LINK_AUTH_FAILURE), 401
    if not supabase_email:
        _log_legacy_link_failure("supabase_email_missing")
        return jsonify(LEGACY_LINK_AUTH_FAILURE), 401

    conn = None
    try:
        conn = get_db()
        legacy_users = conn.execute(
            f"""
            SELECT id, email, password_hash, auth_user_id, password_auth_enabled
            FROM public.users
            WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s
            FOR UPDATE
            """,
            (legacy_email,),
        ).fetchall()
        if not legacy_users:
            _log_legacy_link_failure("legacy_account_not_found")
            conn.rollback()
            return jsonify(LEGACY_LINK_AUTH_FAILURE), 401
        if len(legacy_users) > 1:
            _log_legacy_link_failure("multiple_legacy_accounts")
            conn.rollback()
            return jsonify(LEGACY_LINK_AUTH_FAILURE), 401

        legacy_user = legacy_users[0]
        if not legacy_user["password_auth_enabled"]:
            _log_legacy_link_failure("legacy_password_auth_disabled")
            conn.rollback()
            return jsonify(LEGACY_LINK_AUTH_FAILURE), 401

        if (
            _normalize_email(legacy_user["email"]) != legacy_email
            or _normalize_email(legacy_user["email"]) != supabase_email
        ):
            _log_legacy_link_failure("email_mismatch")
            conn.rollback()
            return jsonify(LEGACY_LINK_AUTH_FAILURE), 401

        try:
            password_matches = check_password_hash(
                legacy_user["password_hash"],
                password,
            )
        except (TypeError, ValueError):
            password_matches = False

        if not password_matches:
            _log_legacy_link_failure("password_mismatch_or_unsupported_hash")
            conn.rollback()
            return jsonify(LEGACY_LINK_AUTH_FAILURE), 401

        existing_auth_user_id = legacy_user["auth_user_id"]
        if existing_auth_user_id is not None:
            if str(existing_auth_user_id).lower() == auth_user_id.lower():
                conn.rollback()
                return jsonify({
                    "success": True,
                    "message": "Account is already linked.",
                    "already_linked": True,
                })
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "This account cannot be linked.",
            }), 409

        mapped_user = conn.execute(
            """
            SELECT id
            FROM public.users
            WHERE auth_user_id = %s AND id <> %s
            FOR UPDATE
            """,
            (auth_user_id, legacy_user["id"]),
        ).fetchone()
        if mapped_user is not None:
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "This account cannot be linked.",
            }), 409

        linked_user = conn.execute(
            """
            UPDATE public.users
            SET auth_user_id = %s
            WHERE id = %s AND auth_user_id IS NULL
            RETURNING id
            """,
            (auth_user_id, legacy_user["id"]),
        ).fetchone()
        if linked_user is None:
            conn.rollback()
            return jsonify({
                "success": False,
                "message": "This account cannot be linked.",
            }), 409

        conn.commit()
        return jsonify({
            "success": True,
            "message": "Account linked successfully.",
            "already_linked": False,
        })
    except psycopg2.IntegrityError as error:
        if conn is not None:
            conn.rollback()
        constraint_name = getattr(getattr(error, "diag", None), "constraint_name", None)
        if constraint_name == "users_auth_user_id_key":
            return jsonify({
                "success": False,
                "message": "This account cannot be linked.",
            }), 409
        return jsonify({
            "success": False,
            "message": "Account linking is temporarily unavailable.",
        }), 500
    except (psycopg2.Error, RuntimeError):
        if conn is not None:
            conn.rollback()
        return jsonify({
            "success": False,
            "message": "Account linking is temporarily unavailable.",
        }), 500
    except Exception:
        if conn is not None:
            conn.rollback()
        return jsonify({
            "success": False,
            "message": "Account linking is temporarily unavailable.",
        }), 500
    finally:
        if conn is not None:
            conn.close()


@app.route("/api/profile", methods=["GET"])
@app.route("/api/profile/<path:email>", methods=["GET"])
@require_supabase_auth
def get_profile(email=None):
    authenticated_user = g.authenticated_user
    user_id = authenticated_user["id"]
    email = authenticated_user["email"]

    conn = get_db()
    user = conn.execute(
        "SELECT id, name, email, created_at, college, department, semester, profile_image, avatar_filename, total_downloads, total_views FROM public.users WHERE id = %s",
        (user_id,),
    ).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    normalized_uploader_email = NORMALIZED_EMAIL_SQL.format(column="uploader_email")
    total_uploaded_notes = conn.execute(f"SELECT COUNT(*) as cnt FROM notes WHERE {normalized_uploader_email} = %s", (email,)).fetchone()[0]
    total_uploaded_question_papers = conn.execute(f"SELECT COUNT(*) as cnt FROM question_papers WHERE {normalized_uploader_email} = %s", (email,)).fetchone()[0]
    total_uploaded_assignments = conn.execute(f"SELECT COUNT(*) as cnt FROM assignments WHERE {normalized_uploader_email} = %s", (email,)).fetchone()[0]
    note_downloads = conn.execute(
        f"SELECT COALESCE(SUM(download_count), 0) as cnt FROM notes WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    question_paper_downloads = conn.execute(
        f"SELECT COALESCE(SUM(download_count), 0) as cnt FROM question_papers WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    assignment_downloads = conn.execute(
        f"SELECT COALESCE(SUM(download_count), 0) as cnt FROM assignments WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    note_views = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) as cnt FROM notes WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    question_paper_views = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) as cnt FROM question_papers WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    assignment_views = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) as cnt FROM assignments WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    conn.close()

    total_downloads = int(note_downloads or 0) + int(question_paper_downloads or 0) + int(assignment_downloads or 0)
    total_views = int(note_views or 0) + int(question_paper_views or 0) + int(assignment_views or 0)

    profile_image = user["profile_image"] or user["avatar_filename"]
    profile = {
        "name": user["name"],
        "email": user["email"],
        "college": user["college"],
        "department": user["department"],
        "semester": user["semester"],
        "created_at": user["created_at"],
        "profile_image": profile_image,
        "total_uploaded_notes": total_uploaded_notes or 0,
        "total_uploaded_question_papers": total_uploaded_question_papers or 0,
        "total_uploaded_assignments": total_uploaded_assignments or 0,
        "total_downloads": total_downloads or 0,
        "total_views": total_views or 0,
    }

    return jsonify({"success": True, "profile": profile})


@app.route("/api/profile", methods=["PUT"])
@app.route("/api/profile/<path:email>", methods=["PUT"])
@require_supabase_auth
def update_profile(email=None):
    authenticated_user = g.authenticated_user
    user_id = authenticated_user["id"]
    email = authenticated_user["email"]

    data = request.get_json(silent=True) or {}
    college = (data.get("college") or "").strip()
    department = (data.get("department") or "").strip()
    semester = (data.get("semester") or "").strip()

    if not college or not department or not semester:
        return jsonify({
            "success": False,
            "message": "College, department and semester are required"
        }), 400

    conn = get_db()
    user = conn.execute("SELECT id FROM public.users WHERE id = %s", (user_id,)).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    conn.execute(
        "UPDATE public.users SET college = %s, department = %s, semester = %s WHERE id = %s",
        (college, department, semester, user_id),
    )
    conn.commit()

    updated = conn.execute(
        "SELECT name, email, created_at, college, department, semester, profile_image, avatar_filename, total_downloads, total_views FROM public.users WHERE id = %s",
        (user_id,),
    ).fetchone()
    normalized_uploader_email = NORMALIZED_EMAIL_SQL.format(column="uploader_email")
    total_uploaded_notes = conn.execute(f"SELECT COUNT(*) as cnt FROM notes WHERE {normalized_uploader_email} = %s", (email,)).fetchone()[0]
    total_uploaded_question_papers = conn.execute(f"SELECT COUNT(*) as cnt FROM question_papers WHERE {normalized_uploader_email} = %s", (email,)).fetchone()[0]
    total_uploaded_assignments = conn.execute(f"SELECT COUNT(*) as cnt FROM assignments WHERE {normalized_uploader_email} = %s", (email,)).fetchone()[0]
    note_downloads = conn.execute(
        f"SELECT COALESCE(SUM(download_count), 0) as cnt FROM notes WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    question_paper_downloads = conn.execute(
        f"SELECT COALESCE(SUM(download_count), 0) as cnt FROM question_papers WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    assignment_downloads = conn.execute(
        f"SELECT COALESCE(SUM(download_count), 0) as cnt FROM assignments WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    note_views = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) as cnt FROM notes WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    question_paper_views = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) as cnt FROM question_papers WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    assignment_views = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) as cnt FROM assignments WHERE {normalized_uploader_email} = %s",
        (email,),
    ).fetchone()[0]
    conn.close()

    total_downloads = int(note_downloads or 0) + int(question_paper_downloads or 0) + int(assignment_downloads or 0)
    total_views = int(note_views or 0) + int(question_paper_views or 0) + int(assignment_views or 0)

    profile_image = updated["profile_image"] or updated["avatar_filename"]
    profile = {
        "name": updated["name"],
        "email": updated["email"],
        "college": updated["college"],
        "department": updated["department"],
        "semester": updated["semester"],
        "created_at": updated["created_at"],
        "profile_image": profile_image,
        "total_uploaded_notes": total_uploaded_notes or 0,
        "total_uploaded_question_papers": total_uploaded_question_papers or 0,
        "total_uploaded_assignments": total_uploaded_assignments or 0,
        "total_downloads": total_downloads or 0,
        "total_views": total_views or 0,
    }

    return jsonify({"success": True, "profile": profile})


@app.route("/api/notes/<int:note_id>", methods=["PUT"])
@require_supabase_auth
def update_note(note_id):
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    college = data.get("college", "").strip()
    department = data.get("department", "").strip()
    semester = data.get("semester", "").strip()
    subject = data.get("subject", "").strip()

    if not all([title, description, college, department, semester, subject]):
        return jsonify({
            "success": False,
            "message": "All fields are required"
        }), 400

    conn = get_db()
    note = conn.execute("SELECT uploader_email FROM notes WHERE id = %s FOR UPDATE", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    if not _email_matches_owner(note["uploader_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute(
        """
        UPDATE notes
        SET title = %s, description = %s, college = %s, department = %s, semester = %s, subject = %s
        WHERE id = %s
        """,
        (title, description, college, department, semester, subject, note_id),
    )
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Note updated successfully"})


@app.route("/api/notes/<int:note_id>", methods=["DELETE"])
@require_supabase_auth
def delete_note(note_id):
    conn = get_db()
    note = conn.execute("SELECT filename, uploader_email FROM notes WHERE id = %s FOR UPDATE", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    if not _email_matches_owner(note["uploader_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    try:
        delete_storage_file(note["filename"])
    except StorageError as error:
        conn.close()
        return jsonify({"success": False, "message": str(error)}), 503
    conn.execute("DELETE FROM notes WHERE id = %s", (note_id,))
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Note deleted successfully"})


@app.route("/uploads/<path:filename>/download", methods=["GET"])
def download_uploaded_file(filename):
    try:
        bucket, object_path = storage_object_path(filename)
        file_bytes = storage_request("GET", bucket, object_path)
        return send_file(
            BytesIO(file_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=os.path.basename(object_path),
        )
    except StorageError as error:
        return jsonify({"success": False, "message": str(error)}), 503


@app.route("/uploads/<path:filename>", methods=["GET"])
def serve_uploaded_file(filename):
    try:
        bucket, object_path = storage_object_path(filename)
        file_bytes = storage_request("GET", bucket, object_path)

        content_type = "application/octet-stream"
        if object_path.lower().endswith(".pdf"):
            content_type = "application/pdf"
        elif bucket == app.config["PROFILES_BUCKET"]:
            extension = object_path.lower().rsplit(".", 1)[-1] if "." in object_path else ""
            image_types = {
                "gif": "image/gif",
                "jpeg": "image/jpeg",
                "jpg": "image/jpeg",
                "png": "image/png",
                "webp": "image/webp",
            }
            content_type = image_types.get(extension, content_type)

        return send_file(
            BytesIO(file_bytes),
            mimetype=content_type,
            download_name=object_path.rsplit("/", 1)[-1],
        )
    except StorageError as error:
        return jsonify({"success": False, "message": str(error)}), 503


# Favorites (bookmarks) APIs
@app.route("/api/favorites", methods=["POST"])
@require_supabase_auth
def add_favorite():
    data = request.get_json(silent=True) or {}
    user_id = g.authenticated_user["id"]
    note_id = data.get("note_id")

    if not note_id:
        return jsonify({"success": False, "message": "note_id is required"}), 400

    conn = get_db()

    # Verify note exists
    note = conn.execute("SELECT id FROM notes WHERE id = %s", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    try:
        conn.execute(
            "INSERT INTO favorites (user_id, note_id, created_at) VALUES (%s, %s, %s)",
            (user_id, note_id, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
    except IntegrityError:
        # Duplicate favorite
        conn.close()
        return jsonify({"success": False, "message": "Already favorited"}), 400

    conn.close()
    return jsonify({"success": True, "message": "Added to favorites"}), 201


@app.route("/api/favorites", methods=["GET"])
@require_supabase_auth
def get_favorites():
    user_id = g.authenticated_user["id"]

    conn = get_db()
    
    rows = conn.execute(
        """
        SELECT n.id, n.title, n.description, n.college, n.department, n.semester, n.subject,
               n.filename, n.upload_date, n.uploader_email, n.view_count, f.created_at as favorited_at
        FROM notes n
        JOIN favorites f ON f.note_id = n.id
        WHERE f.user_id = %s
        ORDER BY f.created_at DESC
        """,
        (user_id,)
    ).fetchall()
    conn.close()

    notes = [dict(row) for row in rows]
    return jsonify({"success": True, "favorites": notes})


@app.route("/api/favorites/<int:note_id>", methods=["DELETE"])
@require_supabase_auth
def remove_favorite(note_id):
    user_id = g.authenticated_user["id"]

    conn = get_db()
    
    deleted = conn.execute("DELETE FROM favorites WHERE user_id = %s AND note_id = %s", (user_id, note_id)).rowcount
    conn.commit()
    conn.close()

    if deleted:
        return jsonify({"success": True, "message": "Removed from favorites"})
    else:
        return jsonify({"success": False, "message": "Favorite not found"}), 404


# Ratings APIs
@app.route("/api/ratings", methods=["POST"])
@require_supabase_auth
def submit_rating():
    data = request.get_json(silent=True) or {}
    user_id = g.authenticated_user["id"]
    note_id = data.get("note_id")
    rating = data.get("rating")

    if not note_id or rating is None:
        return jsonify({"success": False, "message": "note_id and rating are required"}), 400

    try:
        rating = int(rating)
    except Exception:
        return jsonify({"success": False, "message": "Invalid rating value"}), 400

    if rating < 1 or rating > 5:
        return jsonify({"success": False, "message": "Rating must be between 1 and 5"}), 400

    conn = get_db()
    
    note = conn.execute("SELECT id FROM notes WHERE id = %s", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    existing = conn.execute("SELECT id FROM ratings WHERE user_id = %s AND note_id = %s", (user_id, note_id)).fetchone()

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    if existing:
        conn.execute("UPDATE ratings SET rating = %s, created_at = %s WHERE id = %s", (rating, now, existing[0]))
        action = "updated"
    else:
        conn.execute("INSERT INTO ratings (user_id, note_id, rating, created_at) VALUES (%s, %s, %s, %s)", (user_id, note_id, rating, now))
        action = "created"

    conn.commit()
    conn.close()

    message = "Rating submitted successfully" if action == "created" else "Rating updated successfully"
    return jsonify({"success": True, "action": action, "message": message})


@app.route("/api/ratings/<int:note_id>", methods=["GET"])
def get_ratings_for_note(note_id):
    conn = get_db()
    
    row = conn.execute("SELECT AVG(rating) as avg_rating, COUNT(*) as count FROM ratings WHERE note_id = %s", (note_id,)).fetchone()
    conn.close()

    avg = row[0] or 0
    cnt = row[1] or 0
    # round average to 2 decimals
    try:
        avg = round(float(avg), 2)
    except Exception:
        avg = 0

    return jsonify({"success": True, "average": avg, "count": cnt})


@app.route("/api/my-ratings", methods=["GET"])
@require_supabase_auth
def get_my_ratings():
    user_id = g.authenticated_user["id"]

    conn = get_db()
    rows = conn.execute("SELECT note_id, rating, created_at FROM ratings WHERE user_id = %s", (user_id,)).fetchall()
    conn.close()

    ratings = [dict(r) for r in rows]
    return jsonify({"success": True, "ratings": ratings})


# Comments APIs (minimal safe implementation)
@app.route("/api/comments", methods=["POST"])
@require_supabase_auth
def post_comment():
    data = request.get_json(silent=True) or {}
    note_id = data.get("note_id")
    user_email = g.authenticated_user["email"]
    user_name = g.authenticated_user["name"]
    comment = (data.get("comment") or "").strip()

    if not note_id or comment == "":
        return jsonify({"success": False, "message": "note_id and non-empty comment are required"}), 400

    conn = get_db()
    cur = conn.execute("SELECT id FROM notes WHERE id = %s", (note_id,)).fetchone()
    if cur is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    res = conn.execute(
        "INSERT INTO comments (note_id, user_email, user_name, comment, created_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (note_id, user_email, user_name, comment, now),
    )
    comment_id = res.fetchone()[0]
    conn.commit()
    conn.close()

    return jsonify({"success": True, "comment": {"id": comment_id, "note_id": note_id, "user_email": user_email, "user_name": user_name, "comment": comment, "created_at": now}}), 201


@app.route("/api/comments/<int:note_id>", methods=["GET"])
def get_comments(note_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT id, note_id, user_email, user_name, comment, created_at FROM comments WHERE note_id = %s ORDER BY created_at DESC",
        (note_id,),
    ).fetchall()
    conn.close()

    comments = [dict(r) for r in rows]
    return jsonify({"success": True, "comments": comments})


@app.route("/api/comments/<int:comment_id>", methods=["DELETE"])
@require_supabase_auth
def delete_comment(comment_id):
    conn = get_db()
    row = conn.execute("SELECT id, user_email FROM comments WHERE id = %s FOR UPDATE", (comment_id,)).fetchone()
    if row is None:
        conn.close()
        return jsonify({"success": False, "message": "Comment not found"}), 404

    if not _email_matches_owner(row["user_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute("DELETE FROM comments WHERE id = %s", (comment_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Comment deleted"})


@app.route("/api/question-papers/<int:paper_id>", methods=["PUT"])
@require_supabase_auth
def update_question_paper(paper_id):
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    college = data.get("college", "").strip()
    department = data.get("department", "").strip()
    semester = data.get("semester", "").strip()
    subject = data.get("subject", "").strip()
    year = data.get("year", "").strip()

    if not all([title, description, college, department, semester, subject, year]):
        return jsonify({"success": False, "message": "All fields are required"}), 400

    conn = get_db()
    paper = conn.execute("SELECT uploader_email FROM question_papers WHERE id = %s FOR UPDATE", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    if not _email_matches_owner(paper["uploader_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute(
        """
        UPDATE question_papers
        SET title = %s, description = %s, college = %s, department = %s, semester = %s, subject = %s, year = %s
        WHERE id = %s
        """,
        (title, description, college, department, semester, subject, year, paper_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Question paper updated successfully"})


@app.route("/api/question-papers/<int:paper_id>", methods=["DELETE"])
@require_supabase_auth
def delete_question_paper(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT filename, uploader_email FROM question_papers WHERE id = %s FOR UPDATE", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    if not _email_matches_owner(paper["uploader_email"], g.authenticated_user):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    try:
        delete_storage_file(paper["filename"])
    except StorageError as error:
        conn.close()
        return jsonify({"success": False, "message": str(error)}), 503
    conn.execute("DELETE FROM question_papers WHERE id = %s", (paper_id,))
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Question paper deleted successfully"})


@app.route("/api/question-papers/<int:paper_id>/view", methods=["POST"])
def increment_question_paper_view(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT id, view_count, uploader_email FROM question_papers WHERE id = %s", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    new_count = (paper["view_count"] or 0) + 1
    conn.execute("UPDATE question_papers SET view_count = %s WHERE id = %s", (new_count, paper_id))
    if paper["uploader_email"]:
        conn.execute(
            f"UPDATE users SET total_views = COALESCE(total_views, 0) + 1 "
            f"WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s",
            (paper["uploader_email"],),
        )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "view_count": new_count})


@app.route("/api/question-papers/<int:paper_id>/download", methods=["POST"])
def increment_question_paper_download(paper_id):
    conn = get_db()
    paper = conn.execute("SELECT id, download_count, uploader_email FROM question_papers WHERE id = %s", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    new_count = (paper["download_count"] or 0) + 1
    conn.execute("UPDATE question_papers SET download_count = %s WHERE id = %s", (new_count, paper_id))
    if paper["uploader_email"]:
        conn.execute(
            f"UPDATE users SET total_downloads = COALESCE(total_downloads, 0) + 1 "
            f"WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s",
            (paper["uploader_email"],),
        )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "download_count": new_count})


@app.route("/api/notes/<int:note_id>/view", methods=["POST"])
def increment_view(note_id):
    conn = get_db()
    row = conn.execute("SELECT id, view_count, uploader_email FROM notes WHERE id = %s", (note_id,)).fetchone()
    if row is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    try:
        new_count = (row[1] or 0) + 1
        conn.execute("UPDATE notes SET view_count = %s WHERE id = %s", (new_count, note_id))
        if row["uploader_email"]:
            conn.execute(
                f"UPDATE users SET total_views = COALESCE(total_views, 0) + 1 "
                f"WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s",
                (row["uploader_email"],),
            )
        conn.commit()
    except Exception:
        conn.close()
        return jsonify({"success": False, "message": "Unable to update view count"}), 500

    conn.close()
    return jsonify({"success": True, "view_count": new_count})


@app.route("/api/notes/<int:note_id>/download", methods=["POST"])
def increment_download(note_id):
    conn = get_db()
    note = conn.execute("SELECT id, download_count, uploader_email FROM notes WHERE id = %s", (note_id,)).fetchone()

    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    try:
        new_count = (note["download_count"] or 0) + 1
        conn.execute("UPDATE notes SET download_count = %s WHERE id = %s", (new_count, note_id))
        if note["uploader_email"]:
            conn.execute(
                f"UPDATE users SET total_downloads = COALESCE(total_downloads, 0) + 1 "
                f"WHERE {NORMALIZED_EMAIL_SQL.format(column='email')} = %s",
                (note["uploader_email"],),
            )
        conn.commit()
    except Exception:
        conn.close()
        return jsonify({"success": False, "message": "Unable to update download count"}), 500

    conn.close()
    return jsonify({"success": True, "download_count": new_count})


if __name__ == "__main__":
    app.run(debug=True)
