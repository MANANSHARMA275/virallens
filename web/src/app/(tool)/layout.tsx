import Shell from "@/components/shell/Shell";

/** Home, Analyze and Compare: the graphite tool surface. */
export default function ToolLayout({ children }: { children: React.ReactNode }) {
  return <Shell surface="tool">{children}</Shell>;
}
