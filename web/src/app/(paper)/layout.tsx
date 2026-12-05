import Shell from "@/components/shell/Shell";

/** Research, About and the model card: the paper reading surface. */
export default function PaperLayout({ children }: { children: React.ReactNode }) {
  return <Shell surface="paper">{children}</Shell>;
}
