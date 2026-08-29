import "./Stats.css";

const stats = [
  {
    number: "10,000+",
    title: "Notes",
  },
  {
    number: "5,000+",
    title: "Students",
  },
  {
    number: "300+",
    title: "Subjects",
  },
  {
    number: "50+",
    title: "Colleges",
  },
];

function Stats() {
  return (
    <section className="stats">
      <h2>Our Impact</h2>

      <div className="stats-grid">
        {stats.map((item, index) => (
          <div className="stat-card" key={index}>
            <h3>{item.number}</h3>
            <p>{item.title}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

export default Stats;