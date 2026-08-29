import { useNavigate } from "react-router-dom";
import ThreeHero from "../ThreeHero/ThreeHero";
import "./Hero.css";

function Hero() {
  const navigate = useNavigate();

  return (
    <section className="hero">
      <div className="hero-content">
        <span className="hero-badge">📚 STUDY • SHARE • LEARN</span>
        <h1>Welcome to College Notes Hub</h1>

        <p className="hero-subtitle">Your knowledge. Your college. Your future.</p>

        <div className="hero-buttons">
          <button className="btn-primary" type="button" onClick={() => navigate("/notes")}>
            Explore Notes
          </button>
          <button className="btn-secondary" type="button" onClick={() => navigate("/upload")}>
            Upload Notes
          </button>
        </div>
        <button
          className="hero-scroll-cue"
          type="button"
          onClick={() => document.getElementById("study-universe")?.scrollIntoView({ behavior: "smooth" })}
          aria-label="Scroll to Study Universe"
        >
          <span aria-hidden="true">↓</span>
          <span>Scroll</span>
        </button>
      </div>
      <div className="hero-3d-container">
        <ThreeHero />
      </div>
    </section>
  );
}

export default Hero;