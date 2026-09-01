import os
import re
import sqlite3
import hashlib
import secrets
import smtplib
from datetime import datetime
from email.message import EmailMessage
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
PROFILE_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "profile")
DB_PATH = os.path.join(BASE_DIR, "notes.db")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROFILE_UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["PROFILE_UPLOAD_FOLDER"] = PROFILE_UPLOAD_FOLDER
app.config["DB_PATH"] = DB_PATH
app.config["FRONTEND_URL"] = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
app.config["RESET_TOKEN_MINUTES"] = int(os.getenv("RESET_TOKEN_MINUTES", "45"))

RESET_REQUESTS = {}
RESET_RATE_LIMIT_SECONDS = int(os.getenv("RESET_RATE_LIMIT_SECONDS", "60"))
RESET_RESPONSE = "If an account exists for this email, a password reset link has been sent."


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
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL,
            is_verified INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            college TEXT NOT NULL,
            department TEXT NOT NULL,
            semester TEXT NOT NULL,
            subject TEXT NOT NULL,
            filename TEXT NOT NULL,
            upload_date TEXT NOT NULL,
            uploader_email TEXT,
            status TEXT NOT NULL DEFAULT 'approved',
            deleted_at TEXT
        )
        """
    )

    cursor = conn.execute("PRAGMA table_info(notes)")
    columns = [column[1] for column in cursor.fetchall()]
    if "uploader_email" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN uploader_email TEXT")
    if "view_count" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN view_count INTEGER DEFAULT 0")
    if "download_count" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN download_count INTEGER NOT NULL DEFAULT 0")

    conn.execute("UPDATE notes SET download_count = 0 WHERE download_count IS NULL")

    cursor = conn.execute("PRAGMA table_info(users)")
    user_columns = [c[1] for c in cursor.fetchall()]
    if "college" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN college TEXT")
    if "department" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN department TEXT")
    if "semester" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN semester TEXT")
    if "profile_image" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN profile_image TEXT")
    if "avatar_filename" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN avatar_filename TEXT")
    if "total_downloads" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN total_downloads INTEGER DEFAULT 0")
    if "total_views" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN total_views INTEGER DEFAULT 0")
    if "reset_token_hash" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN reset_token_hash TEXT")
    if "reset_token_expires_at" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN reset_token_expires_at TEXT")
    if "is_verified" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN is_verified INTEGER NOT NULL DEFAULT 1")

    note_columns = [column[1] for column in conn.execute("PRAGMA table_info(notes)").fetchall()]
    if "status" not in note_columns:
        conn.execute("ALTER TABLE notes ADD COLUMN status TEXT NOT NULL DEFAULT 'approved'")
    if "deleted_at" not in note_columns:
        conn.execute("ALTER TABLE notes ADD COLUMN deleted_at TEXT")

    conn.execute("CREATE INDEX IF NOT EXISTS idx_users_verified ON users(is_verified)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_status_deleted ON notes(status, deleted_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_subject ON notes(subject)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_college ON notes(college)")

    # Create favorites table for bookmarking notes
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            note_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, note_id)
        )
        """
    )

    # Create ratings table for storing user ratings per note
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ratings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            note_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, note_id)
        )
        """
    )
    # Create comments table
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            note_id INTEGER NOT NULL,
            user_email TEXT NOT NULL,
            user_name TEXT NOT NULL,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS question_papers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            college TEXT NOT NULL,
            department TEXT NOT NULL,
            semester TEXT NOT NULL,
            subject TEXT NOT NULL,
            year TEXT NOT NULL,
            filename TEXT NOT NULL,
            upload_date TEXT NOT NULL,
            uploader_email TEXT,
            download_count INTEGER NOT NULL DEFAULT 0,
            view_count INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS colleges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            district TEXT,
            university TEXT,
            state TEXT DEFAULT 'Karnataka'
        )
        """
    )
    conn.executemany(
        """
        INSERT OR IGNORE INTO colleges (name, district, university, state)
        VALUES (?, ?, ?, 'Karnataka')
        """,
        KARNATAKA_ENGINEERING_COLLEGES,
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            college TEXT NOT NULL,
            department TEXT NOT NULL,
            semester TEXT NOT NULL,
            subject TEXT NOT NULL,
            year TEXT NOT NULL,
            filename TEXT NOT NULL,
            upload_date TEXT NOT NULL,
            uploader_email TEXT,
            view_count INTEGER NOT NULL DEFAULT 0,
            download_count INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()
    conn.close()
init_db()

@app.route("/")
def home():
    return jsonify({
        "message": "Backend connected successfully!"
    })

@app.route("/api/stats", methods=["GET"])
def get_stats():
    conn = sqlite3.connect(app.config["DB_PATH"])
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
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    query = "SELECT id, name, district, university, state FROM colleges WHERE state = 'Karnataka'"
    params = []
    if search:
        query += " AND name LIKE ?"
        params.append(f"%{search}%")
    if district:
        query += " AND district = ?"
        params.append(district)
    query += " ORDER BY name COLLATE NOCASE LIMIT 50"

    colleges = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(college) for college in colleges])

@app.route("/api/notes", methods=["GET"])
def get_notes():
    uploader_email = request.args.get("uploader_email")
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    query = "SELECT id, title, description, college, department, semester, subject, filename, upload_date, uploader_email, view_count, download_count FROM notes"
    params = []
    if uploader_email:
        query += " WHERE uploader_email = ?"
        params.append(uploader_email)
    query += " ORDER BY id DESC"

    notes = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify([dict(note) for note in notes])


@app.route("/api/trending", methods=["GET"])
def get_trending():
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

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


@app.route("/api/question-papers", methods=["GET"])
def get_question_papers():
    uploader_email = request.args.get("uploader_email")
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    query = "SELECT id, title, description, college, department, semester, subject, year, filename, upload_date, uploader_email, download_count, view_count FROM question_papers"
    params = []
    if uploader_email:
        query += " WHERE uploader_email = ?"
        params.append(uploader_email)
    query += " ORDER BY id DESC"

    papers = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify([dict(paper) for paper in papers])


@app.route("/api/assignments", methods=["GET"])
def get_assignments():
    uploader_email = request.args.get("uploader_email")
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    query = "SELECT id, title, description, college, department, semester, subject, year, filename, upload_date, uploader_email, view_count, download_count FROM assignments"
    params = []
    if uploader_email:
        query += " WHERE uploader_email = ?"
        params.append(uploader_email)
    query += " ORDER BY id DESC"
    assignments = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify([dict(assignment) for assignment in assignments])


@app.route("/api/upload-assignment", methods=["POST"])
def upload_assignment():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    college = request.form.get("college", "").strip()
    department = request.form.get("department", "").strip()
    semester = request.form.get("semester", "").strip()
    subject = request.form.get("subject", "").strip()
    year = request.form.get("year", "").strip()
    uploader_email = request.form.get("uploader_email", "").strip()
    pdf_file = request.files.get("pdf")

    if not all([title, description, college, department, semester, subject, year, uploader_email]) or pdf_file is None:
        return jsonify({"success": False, "message": "All fields are required"}), 400
    if pdf_file.filename == "":
        return jsonify({"success": False, "message": "No file selected"}), 400
    if not pdf_file.filename.lower().endswith(".pdf"):
        return jsonify({"success": False, "message": "Only PDF files are allowed"}), 400

    original_name = pdf_file.filename
    name, ext = os.path.splitext(original_name)
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    stored_filename = f"{name}_{timestamp}{ext}" if ext else f"{name}_{timestamp}"
    pdf_file.save(os.path.join(app.config["UPLOAD_FOLDER"], stored_filename))

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.execute(
        """
        INSERT INTO assignments (title, description, college, department, semester, subject, year, filename, upload_date, uploader_email)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (title, description, college, department, semester, subject, year, stored_filename, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), uploader_email),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Assignment uploaded successfully"})


@app.route("/api/assignments/<int:assignment_id>", methods=["PUT"])
def update_assignment(assignment_id):
    data = request.get_json(silent=True) or {}
    uploader_email = data.get("uploader_email", "").strip()
    fields = [data.get(key, "").strip() for key in ("title", "description", "college", "department", "semester", "subject", "year")]
    if not all(fields) or not uploader_email:
        return jsonify({"success": False, "message": "All fields are required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    assignment = conn.execute("SELECT uploader_email FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
    if assignment is None:
        conn.close()
        return jsonify({"success": False, "message": "Assignment not found"}), 404
    if assignment["uploader_email"] != uploader_email:
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403
    conn.execute(
        "UPDATE assignments SET title = ?, description = ?, college = ?, department = ?, semester = ?, subject = ?, year = ? WHERE id = ?",
        (*fields, assignment_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Assignment updated successfully"})


@app.route("/api/assignments/<int:assignment_id>", methods=["DELETE"])
def delete_assignment(assignment_id):
    uploader_email = request.args.get("uploader_email", "").strip()
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    assignment = conn.execute("SELECT filename, uploader_email FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
    if assignment is None:
        conn.close()
        return jsonify({"success": False, "message": "Assignment not found"}), 404
    if assignment["uploader_email"] != uploader_email:
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403
    conn.execute("DELETE FROM assignments WHERE id = ?", (assignment_id,))
    conn.commit()
    conn.close()
    uploaded_file_path = os.path.join(app.config["UPLOAD_FOLDER"], assignment["filename"])
    if os.path.exists(uploaded_file_path):
        os.remove(uploaded_file_path)
    return jsonify({"success": True, "message": "Assignment deleted successfully"})


def update_assignment_count(assignment_id, field):
    conn = sqlite3.connect(app.config["DB_PATH"])
    cursor = conn.execute(f"UPDATE assignments SET {field} = {field} + 1 WHERE id = ?", (assignment_id,))
    if cursor.rowcount == 0:
        conn.close()
        return None
    count = conn.execute(f"SELECT {field} FROM assignments WHERE id = ?", (assignment_id,)).fetchone()[0]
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
    stored_filename = f"{name}_{timestamp}{ext}" if ext else f"{name}_{timestamp}"
    file_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_filename)
    pdf_file.save(file_path)

    conn = sqlite3.connect(app.config["DB_PATH"])
    uploader_email = request.form.get("uploader_email", None)
    conn.execute(
        """
        INSERT INTO question_papers (title, description, college, department, semester, subject, year, filename, upload_date, uploader_email)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    stored_filename = f"{name}_{timestamp}{ext}" if ext else f"{name}_{timestamp}"

    file_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_filename)
    pdf_file.save(file_path)

    conn = sqlite3.connect(app.config["DB_PATH"])
    uploader_email = request.form.get("uploader_email", None)

    conn.execute(
        """
        INSERT INTO notes (title, description, college, department, semester, subject, filename, upload_date, uploader_email)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    college = data.get("college", "").strip()
    department = data.get("department", "").strip()
    semester = data.get("semester", "").strip()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"success": False, "message": "Name, email and password are required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        conn.close()
        return jsonify({"success": False, "message": "Email already registered"}), 400

    password_hash = generate_password_hash(password)
    created_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    conn.execute(
        """
        INSERT INTO users (name, email, password_hash, created_at, college, department, semester, is_verified)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (name, email, password_hash, created_at, college or None, department or None, semester or None),
    )
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Account created successfully"}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email", "") or "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"success": False, "message": "Email and password are required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    user = conn.execute("SELECT id, name, email, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()

    if user is None:
        return jsonify({"success": False, "message": "Invalid email or password"}), 401

    if not check_password_hash(user["password_hash"], password):
        return jsonify({"success": False, "message": "Invalid email or password"}), 401

    return jsonify({"success": True, "id": user["id"], "name": user["name"], "email": user["email"]})


@app.route("/api/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email", "") or "").strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return jsonify({"success": False, "message": "Please enter a valid email address."}), 400

    dev_setting = os.getenv("RESET_PASSWORD_DEV_MODE")
    dev_mode = dev_setting.lower() == "true" if dev_setting is not None else app.debug
    mail_configured = all(os.getenv(name) for name in ("MAIL_SERVER", "MAIL_USERNAME", "MAIL_PASSWORD"))
    if not mail_configured and not dev_mode:
        return jsonify({"success": False, "message": "Password reset service is temporarily unavailable."}), 503

    now = datetime.utcnow().timestamp()
    client_key = f"{request.remote_addr or 'unknown'}:{hashlib.sha256(email.encode('utf-8')).hexdigest()}"
    if now - RESET_REQUESTS.get(client_key, 0) < RESET_RATE_LIMIT_SECONDS:
        return jsonify({"success": True, "message": RESET_RESPONSE})
    RESET_REQUESTS[client_key] = now

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": True, "message": RESET_RESPONSE})

    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_reset_token(raw_token)
    expires_at = datetime.utcnow().timestamp() + app.config["RESET_TOKEN_MINUTES"] * 60
    conn.execute(
        "UPDATE users SET reset_token_hash = ?, reset_token_expires_at = ? WHERE id = ?",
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
    if not delivered and dev_mode:
        response["development_reset_url"] = reset_url
    elif not delivered:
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

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    user = conn.execute(
        "SELECT id, reset_token_hash, reset_token_expires_at FROM users WHERE reset_token_hash = ?",
        (hash_reset_token(token),),
    ).fetchone()
    if user is None:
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
        "UPDATE users SET password_hash = ?, reset_token_hash = NULL, reset_token_expires_at = NULL WHERE id = ?",
        (generate_password_hash(password), user["id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Password reset successful"})


@app.route("/api/profile", methods=["GET"])
@app.route("/api/profile/<path:email>", methods=["GET"])
def get_profile(email=None):
    email = (email or request.args.get("email") or "").strip().lower()
    if not email:
        return jsonify({"success": False, "message": "Email is required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    user = conn.execute(
        "SELECT id, name, email, created_at, college, department, semester, profile_image, avatar_filename, total_downloads, total_views FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    total_uploaded_notes = conn.execute("SELECT COUNT(*) as cnt FROM notes WHERE uploader_email = ?", (email,)).fetchone()[0]
    total_uploaded_question_papers = conn.execute("SELECT COUNT(*) as cnt FROM question_papers WHERE uploader_email = ?", (email,)).fetchone()[0]
    total_uploaded_assignments = conn.execute("SELECT COUNT(*) as cnt FROM assignments WHERE uploader_email = ?", (email,)).fetchone()[0]
    note_downloads = conn.execute(
        "SELECT COALESCE(SUM(download_count), 0) as cnt FROM notes WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    question_paper_downloads = conn.execute(
        "SELECT COALESCE(SUM(download_count), 0) as cnt FROM question_papers WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    assignment_downloads = conn.execute(
        "SELECT COALESCE(SUM(download_count), 0) as cnt FROM assignments WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    note_views = conn.execute(
        "SELECT COALESCE(SUM(view_count), 0) as cnt FROM notes WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    question_paper_views = conn.execute(
        "SELECT COALESCE(SUM(view_count), 0) as cnt FROM question_papers WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    assignment_views = conn.execute(
        "SELECT COALESCE(SUM(view_count), 0) as cnt FROM assignments WHERE uploader_email = ?",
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
def update_profile(email=None):
    email = (email or request.args.get("email") or "").strip().lower()
    if not email:
        return jsonify({"success": False, "message": "Email is required"}), 400

    data = request.get_json(silent=True) or {}
    college = (data.get("college") or "").strip()
    department = (data.get("department") or "").strip()
    semester = (data.get("semester") or "").strip()

    if not college or not department or not semester:
        return jsonify({
            "success": False,
            "message": "College, department and semester are required"
        }), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    conn.execute(
        "UPDATE users SET college = ?, department = ?, semester = ? WHERE email = ?",
        (college, department, semester, email),
    )
    conn.commit()

    updated = conn.execute(
        "SELECT name, email, created_at, college, department, semester, profile_image, avatar_filename, total_downloads, total_views FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    total_uploaded_notes = conn.execute("SELECT COUNT(*) as cnt FROM notes WHERE uploader_email = ?", (email,)).fetchone()[0]
    total_uploaded_question_papers = conn.execute("SELECT COUNT(*) as cnt FROM question_papers WHERE uploader_email = ?", (email,)).fetchone()[0]
    total_uploaded_assignments = conn.execute("SELECT COUNT(*) as cnt FROM assignments WHERE uploader_email = ?", (email,)).fetchone()[0]
    note_downloads = conn.execute(
        "SELECT COALESCE(SUM(download_count), 0) as cnt FROM notes WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    question_paper_downloads = conn.execute(
        "SELECT COALESCE(SUM(download_count), 0) as cnt FROM question_papers WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    assignment_downloads = conn.execute(
        "SELECT COALESCE(SUM(download_count), 0) as cnt FROM assignments WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    note_views = conn.execute(
        "SELECT COALESCE(SUM(view_count), 0) as cnt FROM notes WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    question_paper_views = conn.execute(
        "SELECT COALESCE(SUM(view_count), 0) as cnt FROM question_papers WHERE uploader_email = ?",
        (email,),
    ).fetchone()[0]
    assignment_views = conn.execute(
        "SELECT COALESCE(SUM(view_count), 0) as cnt FROM assignments WHERE uploader_email = ?",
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
def update_note(note_id):
    data = request.get_json(silent=True) or {}
    uploader_email = data.get("uploader_email")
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

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    note = conn.execute("SELECT uploader_email FROM notes WHERE id = ?", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    if uploader_email and note["uploader_email"] != uploader_email:
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute(
        """
        UPDATE notes
        SET title = ?, description = ?, college = ?, department = ?, semester = ?, subject = ?
        WHERE id = ?
        """,
        (title, description, college, department, semester, subject, note_id),
    )
    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Note updated successfully"})


@app.route("/api/notes/<int:note_id>", methods=["DELETE"])
def delete_note(note_id):
    uploader_email = request.args.get("uploader_email")

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    note = conn.execute("SELECT filename, uploader_email FROM notes WHERE id = ?", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    if uploader_email and note["uploader_email"] != uploader_email:
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    conn.commit()
    conn.close()

    uploaded_file_path = os.path.join(app.config["UPLOAD_FOLDER"], note["filename"])
    if os.path.exists(uploaded_file_path):
        os.remove(uploaded_file_path)

    return jsonify({"success": True, "message": "Note deleted successfully"})


@app.route("/uploads/<path:filename>", methods=["GET"])
def serve_uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# Favorites (bookmarks) APIs
@app.route("/api/favorites", methods=["POST"])
def add_favorite():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    note_id = data.get("note_id")

    if not user_id or not note_id:
        return jsonify({"success": False, "message": "user_id and note_id are required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    # Verify user exists
    user = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    # Verify note exists
    note = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    try:
        conn.execute(
            "INSERT INTO favorites (user_id, note_id, created_at) VALUES (?, ?, ?)",
            (user_id, note_id, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        # Duplicate favorite
        conn.close()
        return jsonify({"success": False, "message": "Already favorited"}), 400

    conn.close()
    return jsonify({"success": True, "message": "Added to favorites"}), 201


@app.route("/api/favorites", methods=["GET"])
def get_favorites():
    user_id = request.args.get("user_id")
    if not user_id:
        return jsonify({"success": False, "message": "user_id query parameter is required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        """
        SELECT n.id, n.title, n.description, n.college, n.department, n.semester, n.subject,
               n.filename, n.upload_date, n.uploader_email, n.view_count, f.created_at as favorited_at
        FROM notes n
        JOIN favorites f ON f.note_id = n.id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC
        """,
        (user_id,)
    ).fetchall()
    conn.close()

    notes = [dict(row) for row in rows]
    return jsonify({"success": True, "favorites": notes})


@app.route("/api/favorites/<int:note_id>", methods=["DELETE"])
def remove_favorite(note_id):
    user_id = request.args.get("user_id") or (request.get_json(silent=True) or {}).get("user_id")
    if not user_id:
        return jsonify({"success": False, "message": "user_id is required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    deleted = conn.execute("DELETE FROM favorites WHERE user_id = ? AND note_id = ?", (user_id, note_id)).rowcount
    conn.commit()
    conn.close()

    if deleted:
        return jsonify({"success": True, "message": "Removed from favorites"})
    else:
        return jsonify({"success": False, "message": "Favorite not found"}), 404


# Ratings APIs
@app.route("/api/ratings", methods=["POST"])
def submit_rating():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    note_id = data.get("note_id")
    rating = data.get("rating")

    if not user_id or not note_id or rating is None:
        return jsonify({"success": False, "message": "user_id, note_id and rating are required"}), 400

    try:
        rating = int(rating)
    except Exception:
        return jsonify({"success": False, "message": "Invalid rating value"}), 400

    if rating < 1 or rating > 5:
        return jsonify({"success": False, "message": "Rating must be between 1 and 5"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    # verify user and note exist
    user = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    note = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    existing = conn.execute("SELECT id FROM ratings WHERE user_id = ? AND note_id = ?", (user_id, note_id)).fetchone()

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    if existing:
        conn.execute("UPDATE ratings SET rating = ?, created_at = ? WHERE id = ?", (rating, now, existing[0]))
        action = "updated"
    else:
        conn.execute("INSERT INTO ratings (user_id, note_id, rating, created_at) VALUES (?, ?, ?, ?)", (user_id, note_id, rating, now))
        action = "created"

    conn.commit()
    conn.close()

    message = "Rating submitted successfully" if action == "created" else "Rating updated successfully"
    return jsonify({"success": True, "action": action, "message": message})


@app.route("/api/ratings/<int:note_id>", methods=["GET"])
def get_ratings_for_note(note_id):
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    row = conn.execute("SELECT AVG(rating) as avg_rating, COUNT(*) as count FROM ratings WHERE note_id = ?", (note_id,)).fetchone()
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
def get_my_ratings():
    user_id = request.args.get("user_id")
    if not user_id:
        return jsonify({"success": False, "message": "user_id is required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT note_id, rating, created_at FROM ratings WHERE user_id = ?", (user_id,)).fetchall()
    conn.close()

    ratings = [dict(r) for r in rows]
    return jsonify({"success": True, "ratings": ratings})


# Comments APIs (minimal safe implementation)
@app.route("/api/comments", methods=["POST"])
def post_comment():
    data = request.get_json(silent=True) or {}
    note_id = data.get("note_id")
    user_email = (data.get("user_email") or "").strip()
    user_name = (data.get("user_name") or "").strip()
    comment = (data.get("comment") or "").strip()

    if not note_id or not user_email or not user_name or comment == "":
        return jsonify({"success": False, "message": "note_id, user_email, user_name and non-empty comment are required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    cur = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
    if cur is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    res = conn.execute(
        "INSERT INTO comments (note_id, user_email, user_name, comment, created_at) VALUES (?, ?, ?, ?, ?)",
        (note_id, user_email, user_name, comment, now),
    )
    conn.commit()
    comment_id = res.lastrowid
    conn.close()

    return jsonify({"success": True, "comment": {"id": comment_id, "note_id": note_id, "user_email": user_email, "user_name": user_name, "comment": comment, "created_at": now}}), 201


@app.route("/api/comments/<int:note_id>", methods=["GET"])
def get_comments(note_id):
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, note_id, user_email, user_name, comment, created_at FROM comments WHERE note_id = ? ORDER BY created_at DESC",
        (note_id,),
    ).fetchall()
    conn.close()

    comments = [dict(r) for r in rows]
    return jsonify({"success": True, "comments": comments})


@app.route("/api/comments/<int:comment_id>", methods=["DELETE"])
def delete_comment(comment_id):
    user_email = request.args.get("user_email") or (request.get_json(silent=True) or {}).get("user_email")
    if not user_email:
        return jsonify({"success": False, "message": "user_email is required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT id, user_email FROM comments WHERE id = ?", (comment_id,)).fetchone()
    if row is None:
        conn.close()
        return jsonify({"success": False, "message": "Comment not found"}), 404

    if str(row["user_email"]) != str(user_email):
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Comment deleted"})


@app.route("/api/question-papers/<int:paper_id>", methods=["PUT"])
def update_question_paper(paper_id):
    data = request.get_json(silent=True) or {}
    uploader_email = data.get("uploader_email")
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    college = data.get("college", "").strip()
    department = data.get("department", "").strip()
    semester = data.get("semester", "").strip()
    subject = data.get("subject", "").strip()
    year = data.get("year", "").strip()

    if not all([title, description, college, department, semester, subject, year]):
        return jsonify({"success": False, "message": "All fields are required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    paper = conn.execute("SELECT uploader_email FROM question_papers WHERE id = ?", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    if uploader_email and paper["uploader_email"] != uploader_email:
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute(
        """
        UPDATE question_papers
        SET title = ?, description = ?, college = ?, department = ?, semester = ?, subject = ?, year = ?
        WHERE id = ?
        """,
        (title, description, college, department, semester, subject, year, paper_id),
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Question paper updated successfully"})


@app.route("/api/question-papers/<int:paper_id>", methods=["DELETE"])
def delete_question_paper(paper_id):
    uploader_email = request.args.get("uploader_email")
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    paper = conn.execute("SELECT filename, uploader_email FROM question_papers WHERE id = ?", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    if uploader_email and paper["uploader_email"] != uploader_email:
        conn.close()
        return jsonify({"success": False, "message": "Unauthorized"}), 403

    conn.execute("DELETE FROM question_papers WHERE id = ?", (paper_id,))
    conn.commit()
    conn.close()

    uploaded_file_path = os.path.join(app.config["UPLOAD_FOLDER"], paper["filename"])
    if os.path.exists(uploaded_file_path):
        os.remove(uploaded_file_path)

    return jsonify({"success": True, "message": "Question paper deleted successfully"})


@app.route("/api/question-papers/<int:paper_id>/view", methods=["POST"])
def increment_question_paper_view(paper_id):
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    paper = conn.execute("SELECT id, view_count, uploader_email FROM question_papers WHERE id = ?", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    new_count = (paper["view_count"] or 0) + 1
    conn.execute("UPDATE question_papers SET view_count = ? WHERE id = ?", (new_count, paper_id))
    if paper["uploader_email"]:
        conn.execute(
            "UPDATE users SET total_views = COALESCE(total_views, 0) + 1 WHERE email = ?",
            (paper["uploader_email"],),
        )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "view_count": new_count})


@app.route("/api/question-papers/<int:paper_id>/download", methods=["POST"])
def increment_question_paper_download(paper_id):
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    paper = conn.execute("SELECT id, download_count, uploader_email FROM question_papers WHERE id = ?", (paper_id,)).fetchone()
    if paper is None:
        conn.close()
        return jsonify({"success": False, "message": "Question paper not found"}), 404

    new_count = (paper["download_count"] or 0) + 1
    conn.execute("UPDATE question_papers SET download_count = ? WHERE id = ?", (new_count, paper_id))
    if paper["uploader_email"]:
        conn.execute(
            "UPDATE users SET total_downloads = COALESCE(total_downloads, 0) + 1 WHERE email = ?",
            (paper["uploader_email"],),
        )
    conn.commit()
    conn.close()
    return jsonify({"success": True, "download_count": new_count})


@app.route("/api/notes/<int:note_id>/view", methods=["POST"])
def increment_view(note_id):
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT id, view_count, uploader_email FROM notes WHERE id = ?", (note_id,)).fetchone()
    if row is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    try:
        new_count = (row[1] or 0) + 1
        conn.execute("UPDATE notes SET view_count = ? WHERE id = ?", (new_count, note_id))
        if row["uploader_email"]:
            conn.execute(
                "UPDATE users SET total_views = COALESCE(total_views, 0) + 1 WHERE email = ?",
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
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    note = conn.execute("SELECT id, download_count, uploader_email FROM notes WHERE id = ?", (note_id,)).fetchone()

    if note is None:
        conn.close()
        return jsonify({"success": False, "message": "Note not found"}), 404

    try:
        new_count = (note["download_count"] or 0) + 1
        conn.execute("UPDATE notes SET download_count = ? WHERE id = ?", (new_count, note_id))
        if note["uploader_email"]:
            conn.execute(
                "UPDATE users SET total_downloads = COALESCE(total_downloads, 0) + 1 WHERE email = ?",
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