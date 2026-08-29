import Hero from "../components/Hero/Hero";
import Features from "../components/Features/Features";
import Categories from "../components/Categories/Categories";
import LatestNotes from "../components/LatestNotes/LatestNotes";
import Stats from "../components/Stats/Stats";
import CTA from "../components/CTA/CTA";
import Footer from "../components/Footer/Footer";
import "../styles/Home.css";

function Home() {
  return (
    <div className="home-page">
      <Hero />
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