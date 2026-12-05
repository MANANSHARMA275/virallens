// Run with: pnpm test
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { parseInline, parseMarkdown, resolveHref } from "./markdown.ts";

const REPO = "https://github.com/example/repo";

test("inline marks: bold, code and links", () => {
  assert.deepEqual(parseInline("a **b** `c` [d](e.md)", REPO), [
    { kind: "text", text: "a " },
    { kind: "strong", children: [{ kind: "text", text: "b" }] },
    { kind: "text", text: " " },
    { kind: "code", text: "c" },
    { kind: "text", text: " " },
    { kind: "link", href: `${REPO}/blob/main/e.md`, children: [{ kind: "text", text: "d" }] },
  ]);
});

test("repo paths become GitHub links; web links stay", () => {
  assert.equal(resolveHref("docs/DATA_CARD.md", REPO), `${REPO}/blob/main/docs/DATA_CARD.md`);
  assert.equal(resolveHref("https://x.org", REPO), "https://x.org");
});

test("a list item's wrapped lines stay in that item", () => {
  const [list] = parseMarkdown("- one\n  more\n- two\n");
  assert.equal(list.kind, "list");
  if (list.kind === "list") assert.equal(list.items.length, 2);
});

test("a table keeps its header and drops the --- row", () => {
  const [t] = parseMarkdown("| A | B |\n| --- | --- |\n| 1 | 2 |\n");
  assert.equal(t.kind, "table");
  if (t.kind === "table") {
    assert.equal(t.head.length, 2);
    assert.equal(t.rows.length, 1);
  }
});

test("the real model card parses into headings, lists and its results table", () => {
  const blocks = parseMarkdown(readFileSync(new URL("../data/model-card.md", import.meta.url), "utf8"), REPO);
  const kinds = new Set(blocks.map((b) => b.kind));
  for (const k of ["heading", "paragraph", "list", "table"]) assert.ok(kinds.has(k as never), k);
  const table = blocks.find((b) => b.kind === "table");
  assert.ok(table && table.kind === "table" && table.rows.length >= 4);
});
