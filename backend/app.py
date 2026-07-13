import os
import sqlite3
from datetime import datetime
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "notes.db")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["DB_PATH"] = DB_PATH


def init_db():
    conn = sqlite3.connect(DB_PATH)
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