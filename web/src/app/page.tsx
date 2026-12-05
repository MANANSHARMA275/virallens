import Nav from "@/components/Nav";
import Analyze from "@/components/sections/Analyze";
import Compare from "@/components/sections/Compare";
import DataStory from "@/components/sections/DataStory";
import Footer from "@/components/sections/Footer";
import Hero from "@/components/sections/Hero";
import HowItWorks from "@/components/sections/HowItWorks";
import Problem from "@/components/sections/Problem";
import Results from "@/components/sections/Results";
import SmoothScroll from "@/components/SmoothScroll";
import { PlaceholderBanner } from "@/components/ui/Placeholder";

export default function Home() {
  return (
    <>
      <SmoothScroll />
      <Nav />
      <main id="top">
        <Hero />
        <Problem />
        <HowItWorks />
        <DataStory />
        <Analyze />
        <Compare />
        <Results />
      </main>
      <Footer />
      <PlaceholderBanner />
    </>
  );
}
