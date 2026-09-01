import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "../styles/Notes.css";
import "../styles/Assignments.css";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

function Assignments() {
  const [assignments, setAssignments] = useState([]);
  const [colleges, setColleges] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [college, setCollege] = useState("All");
  const [department, setDepartment] = useState("All");
  const [semester, setSemester] = useState("All");
  const [subject, setSubject] = useState("All");
  const [year, setYear] = useState("All");
  const navigate = useNavigate();

  useEffect(() => {
    const loadAssignments = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/api/assignments`);
        if (!response.ok) throw new Error("Unable to load assignments.");
        setAssignments(await response.json());
      } catch (err) {
        setError(err.message || "Unable to load assignments.");
      } finally {
        setLoading(false);
      }
    };
    loadAssignments();
  }, []);

  useEffect(() => {
    const loadColleges = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/api/colleges`);
        if (response.ok) setColleges(await response.json());
      } catch (error) {
        void error;
        setColleges([]);
      }
    };
    loadColleges();
  }, []);

  const resetFilters = () => {
    setSearch("");
    setCollege("All");
    setDepartment("All");
    setSemester("All");
    setSubject("All");
    setYear("All");
  };

  const getPdfUrl = (filename) => `${API_BASE_URL}/uploads/${filename}`;

  const openPdf = async (assignment) => {
    window.open(getPdfUrl(assignment.filename), "_blank", "noopener,noreferrer");
    try {
      const response = await fetch(`${API_BASE_URL}/api/assignments/${assignment.id}/view`, { method: "POST" });
      const result = await response.json();
      if (response.ok && result.success) {
        setAssignments((items) => items.map((item) => item.id === assignment.id ? { ...item, view_count: result.view_count } : item));
      }
    } catch (error) {
      setError(error.message || "Unable to update assignment view count.");
    }
  };

  const downloadPdf = async (assignment) => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/assignments/${assignment.id}/download`, { method: "POST" });
      const result = await response.json();
      if (!response.ok || !result.success) throw new Error(result.message || "Unable to update download count.");
      setAssignments((items) => items.map((item) => item.id === assignment.id ? { ...item, download_count: result.download_count } : item));
    } catch (err) {
      setError(err.message || "Unable to download assignment.");
    }
    const anchor = document.createElement("a");
    anchor.href = getPdfUrl(assignment.filename);
    anchor.download = assignment.filename;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
  };

  const collegeOptions = Array.from(new Set([...colleges.map((item) => item.name), ...assignments.map((item) => item.college)])).sort((a, b) => a.localeCompare(b));
  const filtered = assignments.filter((assignment) => {
    const query = search.trim().toLowerCase();
    const matchesSearch = !query || [assignment.title, assignment.subject, assignment.college, assignment.department, assignment.year]
      .some((value) => String(value || "").toLowerCase().includes(query));
    return matchesSearch && (college === "All" || assignment.college === college) &&
      (department === "All" || assignment.department === department) &&
      (semester === "All" || assignment.semester === semester) &&
      (subject === "All" || assignment.subject === subject) && (year === "All" || assignment.year === year);
  });

  return (
    <div className="notes-page">
      <section className="notes-hero"><div className="notes-hero__content"><span className="notes-pill">Assignments</span><h1>Find assignments</h1><p>Browse and download assignments shared by your college community.</p></div></section>
      <section className="notes-toolbar">
        <div className="notes-toolbar__top"><div className="notes-toolbar__search"><input type="text" placeholder="Search by title, subject, college, department, or year" value={search} onChange={(event) => setSearch(event.target.value)} /></div><button type="button" className="notes-toolbar__reset" onClick={resetFilters}>Clear Filters</button></div>
        <div className="notes-toolbar__filters">
          <select value={college} onChange={(event) => setCollege(event.target.value)}><option value="All">All Colleges</option>{collegeOptions.map((item) => <option key={item} value={item}>{item}</option>)}</select>
          <select value={department} onChange={(event) => setDepartment(event.target.value)}><option value="All">All Departments</option>{Array.from(new Set(assignments.map((item) => item.department))).sort().map((item) => <option key={item} value={item}>{item}</option>)}</select>
          <select value={semester} onChange={(event) => setSemester(event.target.value)}><option value="All">All Semesters</option>{Array.from(new Set(assignments.map((item) => item.semester))).sort().map((item) => <option key={item} value={item}>Semester {item}</option>)}</select>
          <select value={subject} onChange={(event) => setSubject(event.target.value)}><option value="All">All Subjects</option>{Array.from(new Set(assignments.map((item) => item.subject))).sort().map((item) => <option key={item} value={item}>{item}</option>)}</select>
          <select value={year} onChange={(event) => setYear(event.target.value)}><option value="All">All Years</option>{Array.from(new Set(assignments.map((item) => item.year))).sort().map((item) => <option key={item} value={item}>{item}</option>)}</select>
        </div>
      </section>
      {loading && <p className="notes-state">Loading assignments...</p>}
      {error && <p className="notes-state notes-state--error">{error}</p>}
      {!loading && !error && filtered.length === 0 && <div className="notes-empty"><div className="assignment-empty-icon" aria-hidden="true">📝</div><h3>No Assignments Available</h3><p>Be the first student to upload an assignment.</p><button className="note-action note-action--primary" onClick={() => navigate("/upload")}>Upload Assignment</button></div>}
      <section className="notes-grid">
        {filtered.map((assignment) => <article className="note-card" key={assignment.id}>
          <div className="note-card__top"><div className="note-icon">📄</div><span className="note-badge">{assignment.department}</span></div>
          <h3>{assignment.title}</h3><p className="note-description">{assignment.description}</p>
          <div className="note-meta"><span>🏫 <strong>College:</strong> {assignment.college}</span><span>🎓 <strong>Department:</strong> {assignment.department}</span><span>📚 <strong>Semester:</strong> {assignment.semester}</span><span>📖 <strong>Subject:</strong> {assignment.subject}</span><span>📅 <strong>Year:</strong> {assignment.year}</span><span>📅 <strong>Uploaded:</strong> {assignment.upload_date}</span><span>👁 <strong>Views:</strong> {assignment.view_count ?? 0}</span><span>⬇ <strong>Downloads:</strong> {assignment.download_count ?? 0}</span></div>
          <div className="note-actions"><button className="note-action note-action--primary" onClick={() => openPdf(assignment)}>View PDF</button><button className="note-action note-action--secondary" onClick={() => downloadPdf(assignment)}>Download PDF</button></div>
        </article>)}
      </section>
    </div>
  );
}

export default Assignments;
