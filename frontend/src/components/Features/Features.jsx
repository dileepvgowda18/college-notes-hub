import "./Features.css";

const features = [
  {
    icon: "📚",
    title: "Study Notes",
    description: "Access high-quality notes uploaded by students."
  },
  {
    icon: "📝",
    title: "Assignments",
    description: "Find assignment solutions and references."
  },
  {
    icon: "📄",
    title: "Question Papers",
    description: "Download previous year exam papers."
  },
  {
    icon: "☁️",
    title: "Easy Upload",
    description: "Share notes and help other students."
  }
];

function Features() {
  return (
    <section className="features">
      <h2>Why Choose College Notes Hub?</h2>

      <div className="feature-grid">
        {features.map((feature, index) => (
          <div className="feature-card" key={index}>
            <div className="feature-icon">{feature.icon}</div>
            <h3>{feature.title}</h3>
            <p>{feature.description}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

export default Features;