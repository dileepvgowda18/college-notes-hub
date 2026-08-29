import Hero from "../components/Hero/Hero";
import Features from "../components/Features/Features";
import Categories from "../components/Categories/Categories";
import LatestNotes from "../components/LatestNotes/LatestNotes";
import Stats from "../components/Stats/Stats";
import CTA from "../components/CTA/CTA";
import Footer from "../components/Footer/Footer";
import { Link } from "react-router-dom";
import "../styles/Home.css";

const studyResources = [
  { label: "Notes", description: "Latest study resources", path: "/notes", icon: "📚" },
  { label: "Papers", description: "Previous year questions", path: "/question-papers", icon: "▤" },
  { label: "Assignments", description: "Solutions and references", path: "/assignments", icon: "✎" },
];

function Home() {
  return (
    <div className="home-page">
      <Hero />
      <section className="study-universe" id="study-universe" aria-labelledby="study-universe-title">
        <div className="study-universe__intro">
          <p className="study-universe__eyebrow">✦ Study Universe</p>
          <h2 id="study-universe-title">Everything you need to move forward.</h2>
          <p>Find the right resource for the next chapter of your study journey.</p>
        </div>
        <div className="study-universe__links">
          {studyResources.map((resource) => (
            <Link className="study-universe__link" to={resource.path} key={resource.label}>
              <span className="study-universe__icon" aria-hidden="true">{resource.icon}</span>
              <span>
                <strong>{resource.label}</strong>
                <small>{resource.description}</small>
              </span>
              <span className="study-universe__arrow" aria-hidden="true">↗</span>
            </Link>
          ))}
        </div>
      </section>
      <Features />
      <Categories />
      <LatestNotes />
      <Stats />
      <CTA />
      <Footer />
    </div>
  );
}

export default Home;