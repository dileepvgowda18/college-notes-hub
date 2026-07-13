import "./LatestNotes.css";

const notes = [
  {
    subject: "Database Management System",
    semester: "Semester 5",
    department: "Computer Science",
  },
  {
    subject: "Operating Systems",
    semester: "Semester 4",
    department: "Information Science",
  },
  {
    subject: "Data Structures",
    semester: "Semester 3",
    department: "Computer Science",
  },
  {
    subject: "Digital Electronics",
    semester: "Semester 3",
    department: "Electronics",
  },
];

function LatestNotes() {
  return (
    <section className="latest-notes">
      <h2>Latest Notes</h2>

      <div className="notes-grid">
        {notes.map((note, index) => (
          <div className="note-card" key={index}>
            <div className="note-icon">📄</div>

            <h3>{note.subject}</h3>

            <p>{note.semester}</p>
            <p>{note.department}</p>

            <button>Download</button>
          </div>
        ))}
      </div>
    </section>
  );
}

export default LatestNotes;