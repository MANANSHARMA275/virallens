import type { Metadata } from "next";

import AnalyzeTool from "@/components/tools/AnalyzeTool";

export const metadata: Metadata = {
  title: "Analyze a video",
  description: "Upload a short video and see how its first seconds rank against 4,500 Snapchat Spotlight videos.",
};

export default function AnalyzePage() {
  return <AnalyzeTool />;
}
