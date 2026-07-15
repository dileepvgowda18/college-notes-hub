import { useEffect, useState } from "react";
import "../styles/Notes.css";
import { useAuth } from "../context/AuthContext";

function Favorites() {
  const { user } = useAuth();
  const [favorites, setFavorites] = useState([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState({ visible: false, message: "" });
  const apiBaseUrl = "http://127.0.0.1:5000";

  useEffect(() => {
    const load = async () => {
      if (!user || !user.id) {
        setFavorites([]);
        setLoading(false);
        return;
      }
      try {
        const res = await fetch(`${apiBaseUrl}/api/favorites?user_id=${user.id}`);
        const data = await res.json();
        if (res.ok) {
          setFavorites(data.favorites || []);
        }
      } catch (err) {
        // ignore
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [user]);

  const showToast = (message) => {
    setToast({ visible: true, message });
    setTimeout(() => setToast({ visible: false, message: "" }), 2200);
  };

  const removeFavorite = async (noteId) => {
    if (!user || !user.id) {
      showToast("Login to manage favorites");
      return;
    }
    try {
      const res = await fetch(`http://127.0.0.1:5000/api/favorites/${noteId}?user_id=${user.id}`, { method: "DELETE" });
      const body = await res.json();
      if (res.ok && body.success) {
        setFavorites((prev) => prev.filter((n) => n.id !== noteId));
        showToast("Removed from Favorites");
      } else {
        showToast(body.message || "Unable to remove favorite");
      }
    } catch (err) {
      showToast("Unable to remove favorite");
    }
  };

  const getPdfUrl = (filename) => `http://127.0.0.1:5000/uploads/${filename}`;

  return (
    <div className="notes-page">
      <section className="notes-hero">
        <div className="notes-hero__content">
          <span className="notes-pill">Saved</span>
          <h1>My Favorites</h1>
          <p>Your bookmarked notes are shown here for quick access.</p>
        </div>
      </section>

      {loading && <p className="notes-state">Loading favorites...</p>}

      {!loading && favorites.length === 0 && (
        <p className="notes-state">No favorites yet. Add some from the Notes page.</p>
      )}

      <section className="notes-grid">
        {favorites.map((note) => (
          <article className="note-card" key={note.id}>
            <div className="note-card__top">
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <div className="note-icon">📄</div>
                <span className="note-badge">{note.department}</span>
              </div>

              <button aria-label="Remove favorite" className={`favorite-btn favorited`} onClick={() => removeFavorite(note.id)}>
                ❤️
              </button>
            </div>

            <h3>{note.title}</h3>
            <p className="note-description">{note.description}</p>

            <div className="note-meta">
              <span><strong>College:</strong> {note.college}</span>
              <span><strong>Department:</strong> {note.department}</span>
              <span><strong>Semester:</strong> {note.semester}</span>
              <span><strong>Subject:</strong> {note.subject}</span>
              <span><strong>Uploaded:</strong> {note.upload_date || note.uploadDate}</span>
            </div>

            <div className="note-actions">
              <button type="button" className="note-action note-action--primary" onClick={() => window.open(getPdfUrl(note.filename), "_blank", "noopener,noreferrer")}>View PDF</button>
              <button type="button" className="note-action note-action--secondary" onClick={() => {
                const a = document.createElement('a');
                a.href = getPdfUrl(note.filename);
                a.download = note.filename;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
              }}>Download PDF</button>
            </div>
          </article>
        ))}
      </section>

      {toast.visible && (
        <div className="toast toast--show">{toast.message}</div>
      )}
    </div>
  );
}

export default Favorites;
