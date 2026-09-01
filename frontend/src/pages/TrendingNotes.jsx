import { useEffect, useState } from "react";
import "../styles/Notes.css";

function TrendingNotes() {
  const [notes, setNotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL;

  useEffect(() => {
    const fetchTrending = async () => {
      try {
        const response = await fetch(`${apiBaseUrl}/api/trending`);
        if (!response.ok) {
          throw new Error("Failed to load trending notes");
        }
        const data = await response.json();
        setNotes(Array.isArray(data) ? data : data.notes || []);
      } catch (err) {
        setError(err.message || "Unable to load trending notes");
      } finally {
        setLoading(false);
      }
    };

    fetchTrending();
  }, []);

  return (
    <div className="notes-page trending-page">
      <section className="notes-hero">
        <div className="notes-hero__content">
          <span className="notes-pill">Trending now</span>
          <h1>Most popular notes this week.</h1>
          <p>Discover the resources that users are viewing, downloading, and saving the most.</p>
        </div>
      </section>

      {loading && <p className="notes-state">Loading trending notes...</p>}
      {error && <p className="notes-state notes-state--error">{error}</p>}

      {!loading && !error && notes.length === 0 && (
        <p className="notes-state">No trending notes available.</p>
      )}

      {!loading && !error && notes.length > 0 && (
        <section className="notes-grid">
          {notes.map((note, index) => (
            <article className="note-card" key={note.id}>
              <div className="note-card__top">
                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                  <div className="note-icon">🔥</div>
                  <span className="note-badge">#{index + 1}</span>
                </div>
                <span className="note-badge">{note.department}</span>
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

              <div className="trending-stats">
                <span className="note-action note-action--primary">🔥 {Number(note.popularity_score || 0).toFixed(1)}</span>
                <span className="note-action">👁 {note.view_count || 0}</span>
                <span className="note-action">⬇ {note.download_count || 0}</span>
                <span className="note-action">⭐ {Number(note.average_rating || 0).toFixed(1)}</span>
                <span className="note-action">❤️ {note.total_favorites || 0}</span>
              </div>

              <div className="note-actions" style={{ marginTop: "0.9rem" }}>
                <a
                  className="note-action note-action--secondary"
                  href={`${apiBaseUrl}/uploads/${encodeURIComponent(note.filename)}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download PDF
                </a>
              </div>
            </article>
          ))}
        </section>
      )}
    </div>
  );
}

export default TrendingNotes;
