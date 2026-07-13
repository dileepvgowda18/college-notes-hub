import os
import sqlite3
from datetime import datetime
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


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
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
            uploader_email TEXT
        )
        """
    )

    cursor = conn.execute("PRAGMA table_info(notes)")
    columns = [column[1] for column in cursor.fetchall()]
    if "uploader_email" not in columns:
        conn.execute("ALTER TABLE notes ADD COLUMN uploader_email TEXT")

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

    conn.commit()
    conn.close()


init_db()

@app.route("/")
def home():
    return jsonify({
        "message": "Backend connected successfully!"
    })

@app.route("/api/notes", methods=["GET"])
def get_notes():
    uploader_email = request.args.get("uploader_email")
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row

    query = "SELECT id, title, description, college, department, semester, subject, filename, upload_date, uploader_email FROM notes"
    params = []
    if uploader_email:
        query += " WHERE uploader_email = ?"
        params.append(uploader_email)
    query += " ORDER BY id DESC"

    notes = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify([dict(note) for note in notes])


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
        "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (name, email, password_hash, created_at),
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

    total_uploads = conn.execute("SELECT COUNT(*) as cnt FROM notes WHERE uploader_email = ?", (email,)).fetchone()[0]
    conn.close()

    profile_image = user["profile_image"] or user["avatar_filename"]
    profile = {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "created_at": user["created_at"],
        "college": user["college"],
        "department": user["department"],
        "semester": user["semester"],
        "profile_image": profile_image,
        "total_downloads": user["total_downloads"] or 0,
        "total_views": user["total_views"] or 0,
        "total_uploads": total_uploads or 0,
    }

    return jsonify({"success": True, "profile": profile})


@app.route("/api/profile", methods=["PUT"])
@app.route("/api/profile/<path:email>", methods=["PUT"])
def update_profile(email=None):
    email = (email or request.args.get("email") or "").strip().lower()
    if not email:
        return jsonify({"success": False, "message": "Email is required"}), 400

    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form
        profile_file = request.files.get("profile_image")
    else:
        data = request.get_json(silent=True) or {}
        profile_file = None

    name = (data.get("name") or "").strip()
    college = (data.get("college") or "").strip()
    department = (data.get("department") or "").strip()
    semester = (data.get("semester") or "").strip()

    if not name:
        return jsonify({"success": False, "message": "Name is required"}), 400

    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if user is None:
        conn.close()
        return jsonify({"success": False, "message": "User not found"}), 404

    profile_image_filename = None
    if profile_file and profile_file.filename:
        original_name = profile_file.filename
        name_part, ext = os.path.splitext(original_name)
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        stored_name = f"{name_part}_{timestamp}{ext}" if ext else f"{name_part}_{timestamp}"
        save_path = os.path.join(app.config["PROFILE_UPLOAD_FOLDER"], stored_name)
        profile_file.save(save_path)
        profile_image_filename = f"profile/{stored_name}"

    if profile_image_filename:
        conn.execute(
            "UPDATE users SET name = ?, college = ?, department = ?, semester = ?, profile_image = ? WHERE email = ?",
            (name, college, department, semester, profile_image_filename, email),
        )
    else:
        conn.execute(
            "UPDATE users SET name = ?, college = ?, department = ?, semester = ? WHERE email = ?",
            (name, college, department, semester, email),
        )
    conn.commit()

    updated = conn.execute(
        "SELECT id, name, email, created_at, college, department, semester, profile_image, avatar_filename, total_downloads, total_views FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    total_uploads = conn.execute("SELECT COUNT(*) as cnt FROM notes WHERE uploader_email = ?", (email,)).fetchone()[0]
    conn.close()

    profile_image = updated["profile_image"] or updated["avatar_filename"]
    profile = {
        "id": updated["id"],
        "name": updated["name"],
        "email": updated["email"],
        "created_at": updated["created_at"],
        "college": updated["college"],
        "department": updated["department"],
        "semester": updated["semester"],
        "profile_image": profile_image,
        "total_downloads": updated["total_downloads"] or 0,
        "total_views": updated["total_views"] or 0,
        "total_uploads": total_uploads or 0,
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


if __name__ == "__main__":
    app.run(debug=True)