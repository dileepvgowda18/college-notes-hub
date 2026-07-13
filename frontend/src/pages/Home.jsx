import Hero from "../components/Hero/Hero";
import Features from "../components/Features/Features";
import Categories from "../components/Categories/Categories";
import LatestNotes from "../components/LatestNotes/LatestNotes";
import Stats from "../components/Stats/Stats";
import CTA from "../components/CTA/CTA";
import Footer from "../components/Footer/Footer";

function Home() {
  return (
    <>
      <Hero />
      <Features />
      <Categories />
      <LatestNotes />
      <Stats />
      <CTA />
      <Footer />
    </>
  );
}

export default Home;