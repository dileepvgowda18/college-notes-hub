import { useEffect, useState } from "react";
import "../styles/Notes.css";
import { useAuth } from "../context/AuthContext";
import CommentsModal from "../components/CommentsModal/CommentsModal";

// Ratings: show average and allow rating from favorites page

function Favorites() {
  const { user } = useAuth();
  const [favorites, setFavorites] = useState([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState({ visible: false, message: "" });
  const [favoritePending, setFavoritePending] = useState(new Set());
  const [ratingPending, setRatingPending] = useState(new Set());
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
          const favs = data.favorites || [];
          setFavorites(favs);
          // load averages for favorites
          const promises = favs.map((n) => fetch(`${apiBaseUrl}/api/ratings/${n.id}`).then((r) => r.json()));
          const ratingsData = await Promise.all(promises);
          const map = {};
          ratingsData.forEach((d, i) => {
            if (d && d.success) map[favs[i].id] = { average: d.average, count: d.count };
          });
          setRatingsMap(map);
        }
      } catch (err) {
        // ignore
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [user]);

  useEffect(() => { if (favorites.length) fetchCommentCounts(favorites); }, [favorites]);

  const [ratingsMap, setRatingsMap] = useState({});
  const [myRatings, setMyRatings] = useState({});
  const [commentsOpen, setCommentsOpen] = useState(false);
  const [selectedNote, setSelectedNote] = useState(null);
  const [commentCounts, setCommentCounts] = useState({});

  const fetchCommentCounts = async (arr) => {
    try {
      const list = arr || favorites;
      const promises = list.map((n) => fetch(`${apiBaseUrl}/api/comments/${n.id}`).then((r) => r.json()).catch(() => null));
      const results = await Promise.all(promises);
      const map = {};
      results.forEach((res, i) => { if (res && res.success) map[list[i].id] = (res.comments || []).length; });
      setCommentCounts(map);
    } catch (err) {}
  };

  useEffect(() => {
    const loadMyRatings = async () => {
      if (!user || !user.id) return;
      try {
        const res = await fetch(`${apiBaseUrl}/api/my-ratings?user_id=${user.id}`);
        const data = await res.json();
        if (res.ok && data.ratings) {
          const map = {};
          data.ratings.forEach((r) => (map[r.note_id] = r.rating));
          setMyRatings(map);
        }
      } catch (err) {}
    };
    loadMyRatings();
  }, [user]);

  const submitRating = async (noteId, rating) => {
    if (!user || !user.id) {
      showToast("Login to rate");
      return;
    }
    if (ratingPending.has(noteId)) return;
    setRatingPending((pending) => new Set(pending).add(noteId));
    try {
      const res = await fetch(`${apiBaseUrl}/api/ratings`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: user.id, note_id: noteId, rating }),
      });
      const body = await res.json();
      if (res.ok && body.success) {
        setMyRatings((prev) => ({ ...prev, [noteId]: rating }));
        // refresh average for note
        const avgRes = await fetch(`${apiBaseUrl}/api/ratings/${noteId}`);
        const avgBody = await avgRes.json();
        if (avgRes.ok && avgBody.success) {
          setRatingsMap((prev) => ({ ...prev, [noteId]: { average: avgBody.average, count: avgBody.count } }));
        }
        showToast(body.message || "Rating saved");
      } else {
        showToast(body.message || "Unable to save rating");
      }
    } catch (err) {
      showToast("Unable to save rating");
    } finally {
      setRatingPending((pending) => {
        const next = new Set(pending);
        next.delete(noteId);
        return next;
      });
    }
  };

  const showToast = (message) => {
    setToast({ visible: true, message });
    setTimeout(() => setToast({ visible: false, message: "" }), 2200);
  };

  const removeFavorite = async (noteId) => {
    if (!user || !user.id) {
      showToast("Login to manage favorites");
      return;
    }
    if (favoritePending.has(noteId)) return;
    setFavoritePending((pending) => new Set(pending).add(noteId));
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
    } finally {
      setFavoritePending((pending) => {
        const next = new Set(pending);
        next.delete(noteId);
        return next;
      });
    }
  };

  const getPdfUrl = (filename) => `http://127.0.0.1:5000/uploads/${filename}`;

  const openPdf = (note) => {
    try {
      window.open(getPdfUrl(note.filename), "_blank", "noopener,noreferrer");
    } catch (err) {}

    (async () => {
      try {
        const res = await fetch(`http://127.0.0.1:5000/api/notes/${note.id}/view`, { method: 'POST' });
        if (!res.ok) return;
        const body = await res.json();
        if (body && body.success) {
          const newCount = body.view_count || 0;
          setFavorites((prev) => prev.map((n) => (n.id === note.id ? { ...n, view_count: newCount } : n)));
          setCommentCounts((prev) => ({ ...prev }));
        }
      } catch (err) {}
    })();
  };

  return (
    <div className="notes-page">
      <section className="notes-hero">
        <div className="notes-hero__content">
          <span className="notes-pill">Saved resources</span>
          <h1>Favorite Resources</h1>
          <p>Your saved study materials in one place.</p>
          {!loading && <span className="notes-hero__stat">{favorites.length} saved resource{favorites.length === 1 ? "" : "s"}</span>}
        </div>
      </section>

      {loading && <section className="notes-grid notes-grid--skeleton" aria-label="Loading favorites">
        {[1, 2].map((item) => <article className="note-skeleton" key={item}><span /><span /><span /><span /></article>)}
      </section>}

      {!loading && favorites.length === 0 && (
        <div className="notes-empty"><div className="notes-empty__icon" aria-hidden="true">❤️</div><h2>No Favorites Yet</h2><p>Save useful study materials here so you can find them quickly.</p><button type="button" className="note-action note-action--primary" onClick={() => window.location.assign("/notes")}>Browse Notes</button></div>
      )}

      <section className="notes-grid">
        {favorites.map((note) => (
          <article className="note-card" key={note.id}>
            <div className="note-card__top">
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <div className="note-icon">📄</div>
                <span className="note-badge">{note.department}</span>
              </div>

              <button type="button" aria-label="Remove favorite" title="Remove favorite" disabled={favoritePending.has(note.id)} className={`favorite-btn favorited`} onClick={() => removeFavorite(note.id)}>
                ❤️
              </button>
            </div>

            <h3>{note.title}</h3>
            <p className="note-description">{note.description}</p>

            <div className="note-rating">
              <div className="stars" role="img" aria-label={`Rating ${ratingsMap[note.id]?.average || 0}`}>
                {[1,2,3,4,5].map((i) => (
                  <button
                    key={i}
                    className={`star ${ (myRatings[note.id] ? i <= myRatings[note.id] : i <= Math.round(ratingsMap[note.id]?.average || 0)) ? 'filled' : ''}`}
                    onClick={() => submitRating(note.id, i)}
                    onMouseEnter={() => {}}
                    onMouseLeave={() => {}}
                    aria-label={`${i} star`}
                    disabled={ratingPending.has(note.id)}
                  >
                    ★
                  </button>
                ))}
              </div>
              <div className="rating-meta">
                <span className="avg">{ratingsMap[note.id]?.average ?? 0} / 5</span>
                <span className="count">({ratingsMap[note.id]?.count ?? 0} ratings)</span>
              </div>
            </div>

            <div className="note-meta">
              <span><strong>College:</strong> {note.college}</span>
              <span><strong>Department:</strong> {note.department}</span>
              <span><strong>Semester:</strong> {note.semester}</span>
              <span><strong>Subject:</strong> {note.subject}</span>
              <span><strong>Uploaded:</strong> {note.upload_date || note.uploadDate}</span>
            </div>

            <div className="note-actions">
              <button type="button" className="note-action note-action--primary" onClick={() => openPdf(note)}>View PDF</button>
              <button type="button" className="note-action" onClick={() => { setSelectedNote(note); setCommentsOpen(true); }}>Comments ({commentCounts[note.id] || 0})</button>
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
      {commentsOpen && selectedNote && (
        <CommentsModal note={selectedNote} apiBaseUrl={apiBaseUrl} onClose={() => setCommentsOpen(false)} onCommentChange={() => fetchCommentCounts()} />
      )}
    </div>
  );
}

export default Favorites;
