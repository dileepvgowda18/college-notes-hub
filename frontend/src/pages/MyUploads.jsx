import { useEffect, useState } from "react";
import "../styles/Notes.css";
import EditNoteModal from "../components/EditNoteModal/EditNoteModal";

function MyUploads() {
  const [notes, setNotes] = useState([]);
  const [questionPapers, setQuestionPapers] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [userEmail, setUserEmail] = useState("");

  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL;
  const [editNote, setEditNote] = useState(null);

  const getPdfUrl = (filename) => `${apiBaseUrl}/uploads/${filename}`;

  const fetchUploads = async (email) => {
    try {
      const [notesResponse, papersResponse, assignmentsResponse] = await Promise.all([
        fetch(`${apiBaseUrl}/api/notes?uploader_email=${encodeURIComponent(email)}`),
        fetch(`${apiBaseUrl}/api/question-papers?uploader_email=${encodeURIComponent(email)}`),
        fetch(`${apiBaseUrl}/api/assignments?uploader_email=${encodeURIComponent(email)}`),
      ]);

      if (!notesResponse.ok || !papersResponse.ok || !assignmentsResponse.ok) {
        throw new Error("Failed to load your uploads.");
      }

      const [notesData, papersData, assignmentsData] = await Promise.all([notesResponse.json(), papersResponse.json(), assignmentsResponse.json()]);
      setNotes(notesData || []);
      setQuestionPapers(papersData || []);
      setAssignments(assignmentsData || []);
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

  const handleDelete = async (noteId, type = "note") => {
    const confirmDelete = window.confirm(type === "question" ? "Are you sure you want to delete this question paper?" : type === "assignment" ? "Are you sure you want to delete this assignment?" : "Are you sure you want to delete this note?");
    if (!confirmDelete || !userEmail) return;

    try {
      const endpoint = type === "question"
        ? `${apiBaseUrl}/api/question-papers/${noteId}?uploader_email=${encodeURIComponent(userEmail)}`
        : type === "assignment"
          ? `${apiBaseUrl}/api/assignments/${noteId}?uploader_email=${encodeURIComponent(userEmail)}`
          : `${apiBaseUrl}/api/notes/${noteId}?uploader_email=${encodeURIComponent(userEmail)}`;

      const response = await fetch(endpoint, {
        method: "DELETE",
      });
      const result = await response.json();
      if (!response.ok || !result.success) {
        throw new Error(result.message || "Delete failed.");
      }
      if (type === "question") {
        setQuestionPapers((prev) => prev.filter((item) => item.id !== noteId));
      } else if (type === "assignment") {
        setAssignments((prev) => prev.filter((item) => item.id !== noteId));
      } else {
        setNotes((prevNotes) => prevNotes.filter((note) => note.id !== noteId));
      }
    } catch (err) {
      setError(err.message || "Unable to delete upload.");
    }
  };

  const handleEdit = (note, type = "note") => {
    setEditNote(type === "assignment" ? { ...note, assignmentType: type } : note);
  };

  const renderCard = (item, type) => {
    const isQuestionPaper = type === "question";
    const isAssignment = type === "assignment";
    return (
      <article className="note-card" key={item.id}>
        <div className="note-card__top">
          <div className="note-icon">{isQuestionPaper ? "📝" : isAssignment ? "📚" : "📄"}</div>
          <span className="note-badge">{item.department}</span>
        </div>

        <h3>{item.title}</h3>
        <p className="note-description">{isQuestionPaper ? item.subject : item.subject}</p>

        <div className="note-meta">
          <span><strong>College:</strong> {item.college}</span>
          <span><strong>Department:</strong> {item.department}</span>
          <span><strong>Semester:</strong> {item.semester}</span>
          {(isQuestionPaper || isAssignment) && item.year ? <span><strong>Year:</strong> {item.year}</span> : null}
          <span><strong>Uploaded:</strong> {item.upload_date}</span>
        </div>

        <div className="note-actions">
          <button
            type="button"
            className="note-action note-action--primary"
            onClick={() => openPdf(item.filename)}
          >
            View PDF
          </button>
          <button
            type="button"
            className="note-action note-action--secondary"
            onClick={() => downloadPdf(item.filename)}
          >
            Download
          </button>
          {isQuestionPaper || isAssignment ? (
            <>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleEdit(item, isAssignment ? "assignment" : type)}
              >
                Edit
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleDelete(item.id, isAssignment ? "assignment" : "question")}
              >
                Delete
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleEdit(item)}
              >
                Edit
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleDelete(item.id, "note")}
              >
                Delete
              </button>
            </>
          )}
        </div>
      </article>
    );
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

      {!loading && !error && notes.length === 0 && questionPapers.length === 0 && assignments.length === 0 && (
        <p className="notes-state">No uploaded notes, question papers, or assignments found.</p>
      )}

      <section className="notes-grid">
        {notes.map((note) => renderCard(note, "note"))}
        {questionPapers.map((paper) => renderCard(paper, "question"))}
        {assignments.map((assignment) => renderCard(assignment, "assignment"))}
      </section>
      {editNote && (
        <EditNoteModal
          note={editNote}
          type={editNote?.assignmentType || (editNote?.year ? "question" : "note")}
          onClose={() => setEditNote(null)}
          onSaved={(updated) => {
            if (editNote?.assignmentType === "assignment") {
              setAssignments((prev) => prev.map((assignment) => (assignment.id === updated.id ? { ...assignment, ...updated } : assignment)));
            } else if (updated.year) {
              setQuestionPapers((prev) => prev.map((paper) => (paper.id === updated.id ? { ...paper, ...updated } : paper)));
            } else {
              setNotes((prev) => prev.map((n) => (n.id === updated.id ? { ...n, ...updated } : n)));
            }
            setEditNote(null);
          }}
        />
      )}
    </div>
  );
}

export default MyUploads;
