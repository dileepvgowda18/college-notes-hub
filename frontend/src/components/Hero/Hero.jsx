import { useNavigate } from "react-router-dom";
import "./Hero.css";

function Hero() {
  const navigate = useNavigate();

  return (
    <section className="hero">
      <div className="hero-decoration hero-decoration--books" aria-hidden="true">📚</div>
      <div className="hero-decoration hero-decoration--paper" aria-hidden="true">📄</div>
      <div className="hero-decoration hero-decoration--star" aria-hidden="true">⭐</div>
      <div className="hero-content">
        <span className="hero-badge">📚 Study smarter · Share · Learn</span>
        <h1>Welcome to College Notes Hub</h1>

        <p>
          One platform for Notes, Assignments, Previous Year Question Papers,
          and Study Resources.
        </p>

        <div className="hero-buttons">
          <button className="btn-primary" type="button" onClick={() => navigate("/notes")}>Browse Notes</button>
          <button className="btn-secondary" type="button" onClick={() => navigate("/upload")}>Upload Notes</button>
        </div>
      </div>
      <div className="hero-resource-panel" aria-label="Study resources">
        <div className="hero-resource-panel__header"><span aria-hidden="true">✦</span><span>Study resources</span></div>
        <p>Everything you need for your next study session.</p>
        <ul>
          <li><span aria-hidden="true">📄</span><span>Class notes</span><strong>Explore</strong></li>
          <li><span aria-hidden="true">📝</span><span>Assignments</span><strong>Explore</strong></li>
          <li><span aria-hidden="true">📑</span><span>Question papers</span><strong>Explore</strong></li>
        </ul>
        <div className="hero-resource-panel__footer"><span aria-hidden="true">🎓</span> Built for students, by students</div>
      </div>
    </section>
  );
}

export default Hero;