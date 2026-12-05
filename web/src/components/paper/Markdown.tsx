import type { Block, Inline } from "@/lib/markdown";

/** Draws parsed Markdown (lib/markdown.ts) as React elements on the paper surface. */
function Inlines({ items }: { items: Inline[] }) {
  return (
    <>
      {items.map((it, i) => {
        switch (it.kind) {
          case "text":
            return <span key={i}>{it.text}</span>;
          case "strong":
            return (
              <strong key={i} className="font-semibold">
                <Inlines items={it.children} />
              </strong>
            );
          case "code":
            return (
              <code key={i} className="font-mono text-[0.9em]">
                {it.text}
              </code>
            );
          case "link":
            return (
              <a key={i} href={it.href} className="link">
                <Inlines items={it.children} />
              </a>
            );
        }
      })}
    </>
  );
}

export default function Markdown({ blocks, skipTitle = false }: { blocks: Block[]; skipTitle?: boolean }) {
  return (
    <>
      {blocks.map((b, i) => {
        if (b.kind === "heading") {
          if (b.level === 1) return skipTitle ? null : <h1 key={i} className="heading text-2xl">{b.text}</h1>;
          return (
            <h2 key={i} className="heading mt-12 mb-4 font-sans text-xl">
              {b.text}
            </h2>
          );
        }
        if (b.kind === "paragraph")
          return (
            <p key={i} className="mt-4">
              <Inlines items={b.content} />
            </p>
          );
        if (b.kind === "list")
          return (
            <ul key={i} className="mt-4 list-disc space-y-2 pl-6">
              {b.items.map((it, j) => (
                <li key={j}>
                  <Inlines items={it} />
                </li>
              ))}
            </ul>
          );
        return (
          <div key={i} className="mt-5 overflow-x-auto">
            <table className="w-full min-w-[480px] border-collapse font-sans text-base">
              <thead>
                <tr className="border-b border-fg text-left text-sm">
                  {b.head.map((c, j) => (
                    <th key={j} scope="col" className="py-2 pr-4 font-medium">
                      <Inlines items={c} />
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {b.rows.map((r, j) => (
                  <tr key={j} className="border-b border-line align-top">
                    {r.map((c, k) => (
                      <td key={k} className={`py-2.5 pr-4 ${k ? "num" : ""}`}>
                        <Inlines items={c} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      })}
    </>
  );
}
