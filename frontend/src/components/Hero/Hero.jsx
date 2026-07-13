import "./Hero.css";

function Hero() {
  return (
    <section className="hero">
      <div className="hero-content">
        <h1>Welcome to College Notes Hub</h1>

        <p>
          One platform for Notes, Assignments, Previous Year Question Papers,
          and Study Resources.
        </p>

        <div className="hero-buttons">
          <button className="btn-primary">Browse Notes</button>
          <button className="btn-secondary">Upload Notes</button>
        </div>
      </div>
    </section>
  );
}

export default Hero;