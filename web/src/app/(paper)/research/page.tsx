import type { Metadata } from "next";

import Research from "@/components/research/Research";

export const metadata: Metadata = {
  title: "How I built it",
  description: "The data, the links that died, what the model looks at, results with confidence intervals, what went wrong, and the limits.",
};

export default function ResearchPage() {
  return <Research />;
}
