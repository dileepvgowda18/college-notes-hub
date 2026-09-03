import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "../styles/Notes.css";
import "../styles/QuestionPapers.css";
import EditNoteModal from "../components/EditNoteModal/EditNoteModal";
import { useAuth } from "../context/AuthContext";

function QuestionPapers() {
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [college, setCollege] = useState("All");
  const [department, setDepartment] = useState("All");
  const [semester, setSemester] = useState("All");
  const [subject, setSubject] = useState("All");
  const [yearFilter, setYearFilter] = useState("All");
  const [sortBy, setSortBy] = useState("Newest");
  const [colleges, setColleges] = useState([]);
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL;
  const { user } = useAuth();
  const [editPaper, setEditPaper] = useState(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const navigate = useNavigate();

  const fetchPapers = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${apiBaseUrl}/api/question-papers`);
      if (!res.ok) throw new Error("Failed to load question papers");
      const data = await res.json();
      setPapers(data || []);
    } catch (err) {
      setError(err.message || "Unable to load question papers");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchPapers(); }, []);

  useEffect(() => {
    const fetchColleges = async () => {
      try {
        const res = await fetch(`${apiBaseUrl}/api/colleges`);
        if (res.ok) setColleges(await res.json());
      } catch {}
    };
    fetchColleges();
  }, []);

  const resetFilters = () => {
    setSearch("");
    setCollege("All");
    setDepartment("All");
    setSemester("All");
    setSubject("All");
    setYearFilter("All");
  };

  const getPdfUrl = (filename) => `${apiBaseUrl}/uploads/${filename}`;
  const getPdfDownloadUrl = (filename) => `${apiBaseUrl}/uploads/${filename.split("/").map(encodeURIComponent).join("/")}/download`;

  const openPdf = (paper) => {
    try {
      window.open(getPdfUrl(paper.filename), "_blank", "noopener,noreferrer");
    } catch (err) {}

    (async () => {
      try {
        const res = await fetch(`${apiBaseUrl}/api/question-papers/${paper.id}/view`, { method: "POST" });
        if (!res.ok) return;
        const body = await res.json();
        if (body && body.success) {
          const newCount = body.view_count || 0;
          setPapers((prev) => prev.map((p) => (p.id === paper.id ? { ...p, view_count: newCount } : p)));
        }
      } catch (err) {}
    })();
  };

  const downloadPdf = async (paper) => {
    try {
      const response = await fetch(`${apiBaseUrl}/api/question-papers/${paper.id}/download`, { method: "POST" });
      const body = await response.json();
      if (!response.ok || !body.success) throw new Error(body.message || "Unable to update download count");

      setPapers((prev) => prev.map((item) => (item.id === paper.id ? { ...item, download_count: body.download_count ?? (item.download_count || 0) + 1 } : item)));
    } catch (err) {
      // still attempt download
    }

    const anchor = document.createElement("a");
  anchor.href = getPdfDownloadUrl(paper.filename);
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
  };

  const filtered = [...papers]
    .filter((p) => {
      const q = search.toLowerCase().trim();
      const matchesSearch =
        q === "" ||
        p.title.toLowerCase().includes(q) ||
        p.subject.toLowerCase().includes(q) ||
        p.college.toLowerCase().includes(q) ||
        p.department.toLowerCase().includes(q) ||
        (p.year || "").toString().toLowerCase().includes(q);

      const matchesCollege = college === "All" || p.college === college;
      const matchesDepartment = department === "All" || p.department === department;
      const matchesSemester = semester === "All" || p.semester === semester;
      const matchesSubject = subject === "All" || p.subject === subject;
      const matchesYear = yearFilter === "All" || (p.year || "") === yearFilter;

      return matchesSearch && matchesCollege && matchesDepartment && matchesSemester && matchesSubject && matchesYear;
    })
    .sort((a, b) => (sortBy === "Newest" ? b.id - a.id : a.title.localeCompare(b.title)));

  const filtersActive = Boolean(search || college !== "All" || department !== "All" || semester !== "All" || subject !== "All" || yearFilter !== "All");

  return (
    <div className="notes-page question-papers-page">
      <section className="notes-hero">
        <div className="notes-hero__content">
          <span className="notes-pill">Question Papers</span>
          <h1>Prepare smarter with past papers.</h1>
          <p>Find previous year question papers and prepare smarter for your exams.</p>
          {!loading && !error && <span className="notes-hero__stat">Explore {papers.length} papers from your college community</span>}
        </div>
      </section>

      <section className="notes-toolbar">
        <div className="notes-toolbar__top">
          <div className="notes-toolbar__search">
            <span className="notes-search-icon" aria-hidden="true">⌕</span>
            <input
              type="text"
              placeholder="Search question papers by subject, college, year..."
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
            {Array.from(new Set([...colleges.map((c) => c.name), ...papers.map((p) => p.college)])).sort((a, b) => a.localeCompare(b)).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select value={department} onChange={(e) => setDepartment(e.target.value)}>
            <option value="All">All Departments</option>
            {Array.from(new Set(papers.map((p) => p.department))).map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>

          <select value={semester} onChange={(e) => setSemester(e.target.value)}>
            <option value="All">All Semesters</option>
            {Array.from(new Set(papers.map((p) => p.semester))).map((s) => (
              <option key={s} value={s}>Semester {s}</option>
            ))}
          </select>

          <select value={subject} onChange={(e) => setSubject(e.target.value)}>
            <option value="All">All Subjects</option>
            {Array.from(new Set(papers.map((p) => p.subject))).map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <select value={yearFilter} onChange={(e) => setYearFilter(e.target.value)}>
            <option value="All">All Years</option>
            {Array.from(new Set(papers.map((p) => p.year))).map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>

          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
            <option value="Newest">Newest</option>
            <option value="Alphabetical">Alphabetical</option>
          </select>
        </div>
      </section>

      {loading && <section className="notes-grid notes-grid--skeleton" aria-label="Loading question papers">
        {[1, 2, 3, 4].map((item) => <article className="note-skeleton" key={item}><span /><span /><span /><span /></article>)}
      </section>}
      {error && <div className="notes-state notes-state--error"><strong>Unable to load question papers</strong><span>Please try again.</span><button type="button" onClick={fetchPapers}>Try Again</button></div>}

      {!loading && !error && filtered.length === 0 && (
        <div className="notes-empty">
          <div className="notes-empty__icon" aria-hidden="true">📄</div>
          <h2>No Question Papers Found</h2>
          <p>Try changing your search or filters.</p>
          {filtersActive && <button type="button" className="note-action note-action--primary" onClick={resetFilters}>Clear Filters</button>}
          <button className="note-action note-action--secondary" onClick={() => navigate("/upload")}>Upload Question Paper</button>
        </div>
      )}

      <section className="notes-grid">
        {filtered.map((paper) => (
          <article className="note-card" key={paper.id}>
            <div className="note-card__top">
              <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                <div className="note-icon">📄</div>
                <span className="note-badge">{paper.department}</span>
              </div>
              <span className="question-paper-year">{paper.year}</span>
            </div>

            <h3>{paper.title}</h3>
            <p className="question-paper-subject">{paper.subject}</p>
            <p className="note-description">{paper.description}</p>

            <div className="note-meta">
              <span><strong>College:</strong> {paper.college}</span>
              <span><strong>Department:</strong> {paper.department}</span>
              <span><strong>Semester:</strong> {paper.semester}</span>
              <span><strong>Subject:</strong> {paper.subject}</span>
              <span><strong>Year:</strong> {paper.year}</span>
              <span><strong>Uploaded:</strong> {paper.upload_date}</span>
              <span className="note-views">👁 {paper.view_count ?? 0} Views</span>
              <span className="note-views">⬇ {paper.download_count ?? 0} Downloads</span>
            </div>

            <div className="note-actions">
              <button type="button" className="note-action note-action--primary" onClick={() => openPdf(paper)}>View PDF</button>
              <button type="button" className="note-action note-action--secondary" onClick={() => downloadPdf(paper)}>Download PDF</button>
              {user && user.email === paper.uploader_email && (
                <>
                  <button className="note-action" onClick={() => setEditPaper(paper)}>Edit</button>
                  <button className="note-action note-action--secondary" onClick={async () => {
                    const confirmed = window.confirm("Are you sure you want to delete this question paper?");
                    if (!confirmed) return;
                    try {
                      const res = await fetch(`${apiBaseUrl}/api/question-papers/${paper.id}?uploader_email=${encodeURIComponent(user.email)}`, { method: "DELETE" });
                      const body = await res.json();
                      if (!res.ok || !body.success) throw new Error(body.message || "Delete failed");
                      setPapers((prev) => prev.filter((p) => p.id !== paper.id));
                    } catch (err) {
                      setError(err.message || "Unable to delete question paper");
                    }
                  }}>Delete</button>
                </>
              )}
            </div>
          </article>
        ))}
      </section>

      {editPaper && (
        <EditNoteModal
          note={editPaper}
          type="question"
          onClose={() => setEditPaper(null)}
          onSaved={(updated) => setPapers((prev) => prev.map((p) => (p.id === updated.id ? { ...p, ...updated } : p)))}
        />
      )}
    </div>
  );
}

export default QuestionPapers;
