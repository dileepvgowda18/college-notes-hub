import { useEffect, useState } from "react";
import "../styles/Notes.css";

function MyUploads() {
  const [notes, setNotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [userEmail, setUserEmail] = useState("");

  const apiBaseUrl = "http://127.0.0.1:5000";

  const getPdfUrl = (filename) => `${apiBaseUrl}/uploads/${filename}`;

  const fetchUploads = async (email) => {
    try {
      const response = await fetch(`${apiBaseUrl}/api/notes?uploader_email=${encodeURIComponent(email)}`);
      if (!response.ok) {
        throw new Error("Failed to load your uploads.");
      }
      const data = await response.json();
      setNotes(data || []);
    } catch (err) {
      setError(err.message || "Unable to load uploads.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const email = window.localStorage.getItem("userEmail") || "";
    setUserEmail(email);
    if (email) {
      fetchUploads(email);
    } else {
      setError("Please log in to view your uploads.");
      setLoading(false);
    }
  }, []);

  const openPdf = (filename) => {
    window.open(getPdfUrl(filename), "_blank", "noopener,noreferrer");
  };

  const downloadPdf = (filename) => {
    const anchor = document.createElement("a");
    anchor.href = getPdfUrl(filename);
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
  };

  const handleDelete = async (noteId) => {
    const confirmDelete = window.confirm("Are you sure you want to delete this note?");
    if (!confirmDelete || !userEmail) return;

    try {
      const response = await fetch(`${apiBaseUrl}/api/notes/${noteId}?uploader_email=${encodeURIComponent(userEmail)}`, {
        method: "DELETE",
      });
      const result = await response.json();
      if (!response.ok || !result.success) {
        throw new Error(result.message || "Delete failed.");
      }
      setNotes((prevNotes) => prevNotes.filter((note) => note.id !== noteId));
    } catch (err) {
      setError(err.message || "Unable to delete note.");
    }
  };

  const handleEdit = (note) => {
    const title = window.prompt("Edit title", note.title);
    if (title === null) return;

    const subject = window.prompt("Edit subject", note.subject);
    if (subject === null) return;

    const college = window.prompt("Edit college", note.college);
    if (college === null) return;

    const department = window.prompt("Edit department", note.department);
    if (department === null) return;

    const semester = window.prompt("Edit semester", note.semester);
    if (semester === null) return;

    const localConfirm = window.confirm("Save changes to this note?");
    if (!localConfirm) return;

    updateNote({
      id: note.id,
      title: title.trim(),
      subject: subject.trim(),
      college: college.trim(),
      department: department.trim(),
      semester: semester.trim(),
      description: note.description,
    });
  };

  const updateNote = async (noteData) => {
    try {
      const response = await fetch(`${apiBaseUrl}/api/notes/${noteData.id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ...noteData,
          uploader_email: userEmail,
        }),
      });
      const result = await response.json();
      if (!response.ok || !result.success) {
        throw new Error(result.message || "Update failed.");
      }
      setNotes((prevNotes) =>
        prevNotes.map((note) =>
          note.id === noteData.id ? { ...note, ...noteData } : note
        )
      );
    } catch (err) {
      setError(err.message || "Unable to update note.");
    }
  };

  return (
    <div className="notes-page">
      <section className="notes-hero">
        <div className="notes-hero__content">
          <span className="notes-pill">My Uploads</span>
          <h1>Your uploaded notes</h1>
          <p>Manage your own uploaded notes, preview PDFs, edit entries, or delete them.</p>
        </div>
      </section>

      {loading && <p className="notes-state">Loading uploads...</p>}
      {error && <p className="notes-state notes-state--error">{error}</p>}

      {!loading && !error && notes.length === 0 && (
        <p className="notes-state">No uploaded notes found.</p>
      )}

      <section className="notes-grid">
        {notes.map((note) => (
          <article className="note-card" key={note.id}>
            <div className="note-card__top">
              <div className="note-icon">📄</div>
              <span className="note-badge">{note.department}</span>
            </div>

            <h3>{note.title}</h3>
            <p className="note-description">{note.subject}</p>

            <div className="note-meta">
              <span><strong>College:</strong> {note.college}</span>
              <span><strong>Department:</strong> {note.department}</span>
              <span><strong>Semester:</strong> {note.semester}</span>
              <span><strong>Uploaded:</strong> {note.upload_date}</span>
            </div>

            <div className="note-actions">
              <button
                type="button"
                className="note-action note-action--primary"
                onClick={() => openPdf(note.filename)}
              >
                View PDF
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => downloadPdf(note.filename)}
              >
                Download
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleEdit(note)}
              >
                Edit
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleDelete(note.id)}
              >
                Delete
              </button>
            </div>
          </article>
        ))}
      </section>
    </div>
  );
}

export default MyUploads;
