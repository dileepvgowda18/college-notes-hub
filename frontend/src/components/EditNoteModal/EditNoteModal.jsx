import { useState } from "react";
import "../../styles/Notes.css";

export default function EditNoteModal({ note, onClose, onSaved, type = "note" }) {
  const [form, setForm] = useState({
    title: note.title || "",
    description: note.description || "",
    college: note.college || "",
    department: note.department || "",
    semester: note.semester || "",
    subject: note.subject || "",
    year: note.year || "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const apiBaseUrl = "http://127.0.0.1:5000";

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");

    try {
      const uploader_email = window.localStorage.getItem("userEmail") || undefined;
      const body = { ...form };
      if (uploader_email) body.uploader_email = uploader_email;

      const endpoint = type === "question"
        ? `${apiBaseUrl}/api/question-papers/${note.id}`
        : type === "assignment"
          ? `${apiBaseUrl}/api/assignments/${note.id}`
          : `${apiBaseUrl}/api/notes/${note.id}`;

      const res = await fetch(endpoint, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      const result = await res.json();
      if (!res.ok || !result.success) {
        throw new Error(result.message || "Update failed");
      }

      onSaved({ ...note, ...form });
      onClose();
    } catch (err) {
      setError(err.message || "Unable to save changes.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card">
        <header className="modal-header">
          <h3>{type === "question" ? "Edit Question Paper" : type === "assignment" ? "Edit Assignment" : "Edit Note"}</h3>
          <button className="modal-close" onClick={onClose} aria-label="Close">✕</button>
        </header>

        <form className="modal-form" onSubmit={handleSubmit}>
          <label>
            Title
            <input name="title" value={form.title} onChange={handleChange} required />
          </label>

          <label>
            Description
            <textarea name="description" value={form.description} onChange={handleChange} rows={4} required />
          </label>

          <label>
            College
            <input name="college" value={form.college} onChange={handleChange} required />
          </label>

          <label>
            Department
            <input name="department" value={form.department} onChange={handleChange} required />
          </label>

          <label>
            Semester
            <input name="semester" value={form.semester} onChange={handleChange} required />
          </label>

          <label>
            Subject
            <input name="subject" value={form.subject} onChange={handleChange} required />
          </label>

          {(type === "question" || type === "assignment") && (
            <label>
              Year
              <input name="year" value={form.year} onChange={handleChange} required />
            </label>
          )}

          {error && <p className="notes-state notes-state--error">{error}</p>}

          <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem" }}>
            <button type="submit" className="note-action note-action--secondary" disabled={saving}>
              {saving ? "Saving..." : "Save Changes"}
            </button>
            <button type="button" className="note-action" onClick={onClose} disabled={saving}>
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
