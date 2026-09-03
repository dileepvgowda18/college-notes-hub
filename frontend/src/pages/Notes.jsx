import { useEffect, useState } from "react";
import "../styles/Notes.css";
import EditNoteModal from "../components/EditNoteModal/EditNoteModal";
import CommentsModal from "../components/CommentsModal/CommentsModal";
import { useAuth } from "../context/AuthContext";

function Notes() {
  const [notes, setNotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [college, setCollege] = useState("All");
  const [department, setDepartment] = useState("All");
  const [semester, setSemester] = useState("All");
  const [subject, setSubject] = useState("All");
  const [sortBy, setSortBy] = useState("Newest");
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL;
  const [editNote, setEditNote] = useState(null);
  const { user } = useAuth();
  const [favorites, setFavorites] = useState(new Set());
  const [toast, setToast] = useState({ visible: false, message: "" });
  const [ratingsMap, setRatingsMap] = useState({});
  const [myRatings, setMyRatings] = useState({});
  const [hoverRatings, setHoverRatings] = useState({});
  const [commentsOpen, setCommentsOpen] = useState(false);
  const [selectedNote, setSelectedNote] = useState(null);
  const [commentCounts, setCommentCounts] = useState({});
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [favoritePending, setFavoritePending] = useState(new Set());
  const [ratingPending, setRatingPending] = useState(new Set());

  const fetchCommentCounts = async () => {
    try {
      const promises = notes.map((n) => fetch(`${apiBaseUrl}/api/comments/${n.id}`).then((r) => r.json()).catch(() => null));
      const results = await Promise.all(promises);
      const map = {};
      results.forEach((res, i) => { if (res && res.success) map[notes[i].id] = (res.comments || []).length; });
      setCommentCounts(map);
    } catch (err) {
      // ignore
    }
  };

  useEffect(() => { if (notes.length) fetchCommentCounts(); }, [notes]);

  const handleDelete = async (noteId) => {
    const confirmDelete = window.confirm("Are you sure you want to delete this note?");
    if (!confirmDelete) return;

    try {
      const response = await fetch(`${apiBaseUrl}/api/notes/${noteId}`, {
        method: "DELETE",
      });
      const result = await response.json();
      if (!response.ok || !result.success) {
        throw new Error(result.message || "Delete failed.");
      }
      setNotes((prev) => prev.filter((n) => n.id !== noteId));
    } catch (err) {
      setError(err.message || "Unable to delete note.");
    }
  };

  const resetFilters = () => {
    setSearch("");
    setCollege("All");
    setDepartment("All");
    setSemester("All");
    setSubject("All");
  };

  const getPdfUrl = (filename) => `${apiBaseUrl}/uploads/${filename}`;
  const getPdfDownloadUrl = (filename) => `${apiBaseUrl}/uploads/${filename.split("/").map(encodeURIComponent).join("/")}/download`;
  const openPdf = (note) => {
    // Open the PDF immediately (to avoid popup blockers), then increment view count
    try {
      window.open(getPdfUrl(note.filename), "_blank", "noopener,noreferrer");
    } catch (err) {
      // ignore
    }

    (async () => {
      try {
        const res = await fetch(`${apiBaseUrl}/api/notes/${note.id}/view`, { method: "POST" });
        if (!res.ok) return;
        const body = await res.json();
        if (body && body.success) {
          const newCount = body.view_count || 0;
          setNotes((prev) => prev.map((n) => (n.id === note.id ? { ...n, view_count: newCount } : n)));
        }
      } catch (err) {
        // ignore
      }
    })();
  };

  const downloadPdf = async (note) => {
    try {
      const response = await fetch(`${apiBaseUrl}/api/notes/${note.id}/download`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      const body = await response.json();
      if (!response.ok || !body.success) {
        throw new Error(body.message || "Unable to update download count");
      }

      setNotes((prev) =>
        prev.map((item) =>
          item.id === note.id
            ? { ...item, download_count: body.download_count ?? (item.download_count || 0) + 1 }
            : item
        )
      );
      window.dispatchEvent(new Event("download-count-updated"));
    } catch (err) {
      // ignore and still attempt the file download
    }

    const anchor = document.createElement("a");
  anchor.href = getPdfDownloadUrl(note.filename);
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
  };

  const fetchNotes = async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${apiBaseUrl}/api/notes`);
      if (!response.ok) throw new Error("Failed to load notes");
      const data = await response.json();
      setNotes(data || []);
    } catch (err) {
      setError(err.message || "Unable to load notes");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchNotes(); }, []);

  // Load user's favorites
  useEffect(() => {
    const loadFavorites = async () => {
      if (!user || !user.id) return setFavorites(new Set());
      try {
        const res = await fetch(`${apiBaseUrl}/api/favorites?user_id=${user.id}`);
        if (!res.ok) return;
        const data = await res.json();
        const favIds = new Set((data.favorites || []).map((f) => f.id));
        setFavorites(favIds);
      } catch (err) {
        // ignore
      }
    };
    loadFavorites();
  }, [user]);

  // Load my ratings
  useEffect(() => {
    const loadMyRatings = async () => {
      if (!user || !user.id) return setMyRatings({});
      try {
        const res = await fetch(`${apiBaseUrl}/api/my-ratings?user_id=${user.id}`);
        if (!res.ok) return;
        const data = await res.json();
        const map = {};
        (data.ratings || []).forEach((r) => (map[r.note_id] = r.rating));
        setMyRatings(map);
      } catch (err) {}
    };
    loadMyRatings();
  }, [user]);

  // Load averages for visible notes when notes change
  useEffect(() => {
    const loadAverages = async () => {
      if (!notes || notes.length === 0) return;
      try {
        const promises = notes.map((n) => fetch(`${apiBaseUrl}/api/ratings/${n.id}`).then((r) => r.json()));
        const results = await Promise.all(promises);
        const map = {};
        results.forEach((res, i) => {
          if (res && res.success) map[notes[i].id] = { average: res.average, count: res.count };
        });
        setRatingsMap(map);
      } catch (err) {
        // ignore
      }
    };
    loadAverages();
  }, [notes]);

  const showToast = (message) => {
    setToast({ visible: true, message });
    setTimeout(() => setToast({ visible: false, message: "" }), 2200);
  };

  const toggleFavorite = async (noteId) => {
    if (!user || !user.id) {
      showToast("Login to save favorites");
      return;
    }
    if (favoritePending.has(noteId)) return;
    const removing = favorites.has(noteId);
    setFavoritePending((pending) => new Set(pending).add(noteId));

    if (removing) {
      // remove
      try {
        const res = await fetch(`${apiBaseUrl}/api/favorites/${noteId}?user_id=${user.id}`, { method: "DELETE" });
        const body = await res.json();
        if (res.ok && body.success) {
          const next = new Set(favorites);
          next.delete(noteId);
          setFavorites(next);
          showToast("Removed from Favorites");
        } else {
          showToast(body.message || "Unable to remove favorite");
        }
      } catch (err) {
        showToast("Unable to remove favorite");
      }
    } else {
      // add
      try {
        const res = await fetch(`${apiBaseUrl}/api/favorites`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_id: user.id, note_id: noteId }),
        });
        const body = await res.json();
        if (res.ok && body.success) {
          const next = new Set(favorites);
          next.add(noteId);
          setFavorites(next);
          showToast("Added to Favorites");
        } else {
          showToast(body.message || "Unable to add favorite");
        }
      } catch (err) {
        showToast("Unable to add favorite");
      }
    }
    setFavoritePending((pending) => {
      const next = new Set(pending);
      next.delete(noteId);
      return next;
    });
  };

  const filteredNotes = [...notes]
    .filter((note) => {
      const query = search.toLowerCase().trim();
      const matchesSearch =
        query === "" ||
        note.title.toLowerCase().includes(query) ||
        note.subject.toLowerCase().includes(query) ||
        note.college.toLowerCase().includes(query) ||
        note.department.toLowerCase().includes(query) ||
        note.semester.toString().toLowerCase().includes(query);
      const matchesCollege = college === "All" || note.college === college;
      const matchesDepartment = department === "All" || note.department === department;
      const matchesSemester = semester === "All" || note.semester === semester;
      const matchesSubject = subject === "All" || note.subject === subject;

      return matchesSearch && matchesCollege && matchesDepartment && matchesSemester && matchesSubject;
    })
    .sort((a, b) => {
      if (sortBy === "Newest") {
        return b.id - a.id;
      }
      return a.title.localeCompare(b.title);
    });

  const filtersActive = Boolean(search || college !== "All" || department !== "All" || semester !== "All" || subject !== "All");

  return (
    <div className="notes-page">
      <section className="notes-hero">
        <div className="notes-hero__content">
          <span className="notes-pill">Study notes</span>
          <h1>Find notes that move your studies forward.</h1>
          <p>Find useful notes shared by students in your college community.</p>
          {!loading && !error && <span className="notes-hero__stat">Explore {notes.length} notes from your college community</span>}
        </div>
      </section>

      <section className="notes-toolbar">
        <div className="notes-toolbar__top">
          <div className="notes-toolbar__search">
            <span className="notes-search-icon" aria-hidden="true">⌕</span>
            <input
              type="text"
              placeholder="Search notes by title, subject, college..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {search && <button type="button" className="notes-search-clear" onClick={() => setSearch("")} aria-label="Clear search">×</button>}
          </div>

          <div className="notes-toolbar__actions">
            <button type="button" className="notes-filter-toggle" onClick={() => setFiltersOpen((open) => !open)} aria-expanded={filtersOpen}>
              <span aria-hidden="true">☷</span> Filters
            </button>
            {filtersActive && <button type="button" className="notes-toolbar__reset" onClick={resetFilters}>Clear Filters</button>}
          </div>
        </div>

        <div className={`notes-toolbar__filters${filtersOpen ? " is-open" : ""}`}>
          <select value={college} onChange={(e) => setCollege(e.target.value)}>
            <option value="All">All Colleges</option>
            {Array.from(new Set(notes.map((note) => note.college))).map((collegeOption) => (
              <option key={collegeOption} value={collegeOption}>
                {collegeOption}
              </option>
            ))}
          </select>

          <select value={department} onChange={(e) => setDepartment(e.target.value)}>
            <option value="All">All Departments</option>
            {Array.from(new Set(notes.map((note) => note.department))).map((dept) => (
              <option key={dept} value={dept}>
                {dept}
              </option>
            ))}
          </select>

          <select value={semester} onChange={(e) => setSemester(e.target.value)}>
            <option value="All">All Semesters</option>
            {Array.from(new Set(notes.map((note) => note.semester))).map((sem) => (
              <option key={sem} value={sem}>
                Semester {sem}
              </option>
            ))}
          </select>

          <select value={subject} onChange={(e) => setSubject(e.target.value)}>
            <option value="All">All Subjects</option>
            {Array.from(new Set(notes.map((note) => note.subject))).map((subj) => (
              <option key={subj} value={subj}>
                {subj}
              </option>
            ))}
          </select>

          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
            <option value="Newest">Newest</option>
            <option value="Alphabetical">Alphabetical</option>
          </select>
        </div>
      </section>

      {loading && <section className="notes-grid notes-grid--skeleton" aria-label="Loading notes">
        {[1, 2, 3, 4].map((item) => <article className="note-skeleton" key={item}><span /><span /><span /><span /></article>)}
      </section>}
      {error && <div className="notes-state notes-state--error"><strong>Unable to load notes</strong><span>Please try again.</span><button type="button" onClick={fetchNotes}>Try Again</button></div>}

      {!loading && !error && filteredNotes.length === 0 && (
        <div className="notes-empty"><div className="notes-empty__icon" aria-hidden="true">📚</div><h2>No notes found</h2><p>Try changing your search or filters.</p>{filtersActive && <button type="button" className="note-action note-action--primary" onClick={resetFilters}>Clear Filters</button>}</div>
      )}

      <section className="notes-grid">
        {filteredNotes.map((note) => (
          <article className="note-card" key={note.id}>
            <div className="note-card__top">
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <div className="note-icon">📄</div>
                <span className="note-badge">{note.department}</span>
              </div>

              <button
                aria-label={favorites.has(note.id) ? "Remove favorite" : "Add favorite"}
                title={favorites.has(note.id) ? "Remove favorite" : "Add favorite"}
                disabled={favoritePending.has(note.id)}
                className={`favorite-btn ${favorites.has(note.id) ? "favorited" : ""}`}
                onClick={() => toggleFavorite(note.id)}
              >
                {favorites.has(note.id) ? "❤️" : "♡"}
              </button>
            </div>

            <h3>{note.title}</h3>
            <p className="note-description">{note.description}</p>

            <div className="note-rating">
              <div className="stars" role="img" aria-label={`Rating ${ratingsMap[note.id]?.average || 0}`}>
                {[1,2,3,4,5].map((i) => (
                  <button
                    key={i}
                    className={`star ${ (hoverRatings[note.id] ? i <= hoverRatings[note.id] : (myRatings[note.id] ? i <= myRatings[note.id] : i <= Math.round(ratingsMap[note.id]?.average || 0))) ? 'filled' : ''}`}
                    onClick={() => {
                      if (ratingPending.has(note.id)) return;
                      if (!user || !user.id) { showToast('Login to rate'); return; }
                      setRatingPending((pending) => new Set(pending).add(note.id));
                      (async () => {
                        try {
                          const res = await fetch(`${apiBaseUrl}/api/ratings`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ user_id: user.id, note_id: note.id, rating: i }),
                          });
                          const body = await res.json();
                          if (res.ok && body.success) {
                            setMyRatings((prev) => ({ ...prev, [note.id]: i }));
                            // refresh avg
                            const avgRes = await fetch(`${apiBaseUrl}/api/ratings/${note.id}`);
                            const avgBody = await avgRes.json();
                            if (avgRes.ok && avgBody.success) {
                              setRatingsMap((prev) => ({ ...prev, [note.id]: { average: avgBody.average, count: avgBody.count } }));
                            }
                            showToast(body.message || 'Rating saved');
                          } else {
                            showToast(body.message || 'Unable to save rating');
                          }
                        } catch (err) {
                          showToast('Unable to save rating');
                        } finally {
                          setRatingPending((pending) => {
                            const next = new Set(pending);
                            next.delete(note.id);
                            return next;
                          });
                        }
                      })();
                    }}
                    onMouseEnter={() => setHoverRatings((h) => ({ ...h, [note.id]: i }))}
                    onMouseLeave={() => setHoverRatings((h) => ({ ...h, [note.id]: 0 }))}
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
              <span className="note-views">👁 {note.view_count ?? 0} Views</span>
              <span className="note-views">⬇ {note.download_count ?? 0} Downloads</span>
            </div>

            <div className="note-actions">
              <button
                type="button"
                className="note-action note-action--primary"
                onClick={() => openPdf(note)}
              >
                View PDF
              </button>
              <button
                type="button"
                className="note-action"
                onClick={() => { setSelectedNote(note); setCommentsOpen(true); }}
              >
                Comments ({commentCounts[note.id] || 0})
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => downloadPdf(note)}
              >
                Download PDF
              </button>
              <button
                type="button"
                className="note-action note-action--secondary"
                onClick={() => handleDelete(note.id)}
              >
                Delete
              </button>
              <button
                type="button"
                className="note-action"
                onClick={() => setEditNote(note)}
              >
                Edit
              </button>
            </div>
          </article>
        ))}
      </section>

      {editNote && (
        <EditNoteModal
          note={editNote}
          onClose={() => setEditNote(null)}
          onSaved={(updated) => setNotes((prev) => prev.map((n) => (n.id === updated.id ? { ...n, ...updated } : n)))}
        />
      )}
      {commentsOpen && selectedNote && (
        <CommentsModal note={selectedNote} apiBaseUrl={apiBaseUrl} onClose={() => setCommentsOpen(false)} onCommentChange={() => fetchCommentCounts()} />
      )}
      {toast.visible && <div className="toast toast--show">{toast.message}</div>}
    </div>
  );
}

export default Notes;
