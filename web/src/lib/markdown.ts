/**
 * A tiny Markdown reader for ONE trusted file: MODEL_CARD.md (copied to src/data/model-card.md).
 * It knows only what that file uses: # headings, paragraphs, "- " lists (with wrapped lines), tables,
 * **bold**, `code` and [links](url). It returns plain data; components/paper/Markdown.tsx turns it into
 * React elements, so no HTML string is ever injected into the page.
 */

export type Inline =
  | { kind: "text"; text: string }
  | { kind: "strong"; children: Inline[] }
  | { kind: "code"; text: string }
  | { kind: "link"; href: string; children: Inline[] };

export type Block =
  | { kind: "heading"; level: number; text: string }
  | { kind: "paragraph"; content: Inline[] }
  | { kind: "list"; items: Inline[][] }
  | { kind: "table"; head: Inline[][]; rows: Inline[][][] };

/** Links inside the card point at repo files ("docs/DATA_CARD.md"); on the website they go to GitHub. */
export function resolveHref(href: string, repo: string): string {
  if (/^(https?:|mailto:|#)/.test(href)) return href;
  return `${repo}/blob/main/${href.replace(/^\.\//, "")}`;
}

export function parseInline(src: string, repo = ""): Inline[] {
  const out: Inline[] = [];
  // One pattern for the three marks; whatever lies between matches is plain text.
  const re = /\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)/g;
  let last = 0;
  for (let m = re.exec(src); m; m = re.exec(src)) {
    if (m.index > last) out.push({ kind: "text", text: src.slice(last, m.index) });
    if (m[1] != null) out.push({ kind: "strong", children: parseInline(m[1], repo) });
    else if (m[2] != null) out.push({ kind: "code", text: m[2] });
    else out.push({ kind: "link", href: resolveHref(m[4], repo), children: parseInline(m[3], repo) });
    last = re.lastIndex;
  }
  if (last < src.length) out.push({ kind: "text", text: src.slice(last) });
  return out;
}

const cells = (line: string) =>
  line
    .trim()
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((c) => c.trim());

export function parseMarkdown(src: string, repo = ""): Block[] {
  const lines = src.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    const h = /^(#{1,6})\s+(.*)$/.exec(line);
    if (h) {
      blocks.push({ kind: "heading", level: h[1].length, text: h[2].trim() });
      i++;
      continue;
    }
    if (line.trimStart().startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trimStart().startsWith("|")) {
        const r = cells(lines[i]);
        if (!r.every((c) => /^:?-{3,}:?$/.test(c))) rows.push(r); // skip the | --- | separator row
        i++;
      }
      const [head = [], ...body] = rows;
      blocks.push({
        kind: "table",
        head: head.map((c) => parseInline(c, repo)),
        rows: body.map((r) => r.map((c) => parseInline(c, repo))),
      });
      continue;
    }
    if (/^- /.test(line)) {
      const items: string[] = [];
      while (i < lines.length && (/^- /.test(lines[i]) || (/^\s+\S/.test(lines[i]) && items.length))) {
        if (/^- /.test(lines[i])) items.push(lines[i].slice(2).trim());
        else items[items.length - 1] += " " + lines[i].trim(); // a wrapped line belongs to the item above
        i++;
      }
      blocks.push({ kind: "list", items: items.map((t) => parseInline(t, repo)) });
      continue;
    }
    // A paragraph: lines until a blank line or the start of another block. In this file, a line that
    // starts with **Bold:** begins a new paragraph (the card writes "**Intended use:** ..." one per line).
    const para: string[] = [line.trim()];
    i++;
    while (i < lines.length && lines[i].trim() && !/^(#|- |\||\*\*)/.test(lines[i].trimStart())) {
      para.push(lines[i].trim());
      i++;
    }
    blocks.push({ kind: "paragraph", content: parseInline(para.join(" "), repo) });
  }
  return blocks;
}
