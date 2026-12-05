import type { Metadata } from "next";

import CompareTool from "@/components/tools/CompareTool";

export const metadata: Metadata = {
  title: "Compare two edits",
  description: "Two versions of one video, one playhead through both, and a verdict that says when it's too close to call.",
};

export default function ComparePage() {
  return <CompareTool />;
}
