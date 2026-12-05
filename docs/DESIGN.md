# ViralLens website design

The website only. The backend, the model and the API contract (`web/src/lib/api.ts` = `schemas.py`) stay as
they are.

## Concept

A small, precise video tool (like a review screen or an editor's timeline) plus a research write-up.

The signature element is **the first-5-seconds timeline**:
- a filmstrip of frames from 0 to 5 s;
- the audio waveform;
- a playhead;
- timecodes (`00:02.7`);
- markers at exact moments: the first cut, silent stretches, loud moments.

Timecodes replace section numbering. If something on a page doesn't help someone judge or improve the
first seconds of a video, it doesn't belong on that page.

## Pages (Next.js app router, one shared layout)

| URL | What it is | Surface |
| --- | --- | --- |
| `/` | Short home (about 3 screens): H1, one factual sentence, "Analyze a video", the phone with the countdown clip and a timeline whose playhead follows the clip, an example report (real components, made-up clip), a plain list of links | graphite |
| `/analyze` | The tool. Controls on the left (4 columns), report on the right (8 columns). Before upload the report area is an empty timeline that is also the drop target | graphite |
| `/compare` | Two timelines stacked with one shared playhead, scores side by side, verdict in plain words (12-point rule, `lib/compare.ts`) | graphite |
| `/research` | Long-form article: byline, reading time, contents on the left, sections from "Why the opening matters" to "Reproduce it"; `#limits` anchor | paper |
| `/about` | Who built it and why, the stack, links | paper |
| `/model-card` | MODEL_CARD.md rendered | paper |

### The /analyze report, in order
1. **Score.** "Better than about 79% of videos in the dataset", with the 80% range as a band on a 0-100 axis.
2. **Timeline.** Filmstrip and waveform are made in the browser from the user's own file (video + canvas,
   Web Audio). Markers come from API values: `seconds_to_first_cut`, `silence_share_first3s` (shaded),
   `loudness_db_first3s`. No extra upload, no API change.
3. **What moved the score.** Ranked horizontal bars in points (SHAP), teal = helps and amber = hurts,
   always with a +/- sign. Each row shows the user's value and one plain sentence. Reasons tied to a moment
   are marked on the timeline too.
4. **Tips**, each linked to its reason or timestamp.
5. **Similar videos**: a table of statistics only.
6. **Small print**: the model, test Spearman with its CI, "your video is deleted after processing".

## Tokens (CSS variables, `web/src/app/globals.css`)

```css
/* tool surface (/, /analyze, /compare) */
--bg: #161719;      /* page */
--panel: #1e2023;   /* raised areas, filmstrip track */
--line: #2c2f34;    /* 1 px separators */
--text: #ececec;
--muted: #a3a6ad;   /* 7.4:1 on --bg, 6.7:1 on --panel */

/* paper surface (/research, /about, /model-card) */
--paper: #f4f1ea;
--ink: #1a1a1a;
--ink-muted: #5b5b5b; /* 6.0:1 on --paper */

/* one accent + two data colours */
--red: #ff4a2e;     /* playhead, primary button, key marker */
--helps: #2fa58f;   /* teal, always with a + sign */
--hurts: #e39a2b;   /* amber, always with a - sign */
```

Checked contrast (WCAG AA needs 4.5:1 for text):
- dark text (#161719) on the red button: 5.4:1;
- red text on graphite: 5.4:1;
- teal on graphite: 5.9:1;
- amber on graphite: 7.6:1.

Red on paper is only 3.0:1, so on paper pages, text and links use darker variants:
- `--red-ink: #c5321a` (4.8:1);
- `--helps-ink: #1d7262` (5.1:1);
- `--hurts-ink: #94600f` (4.7:1).

### Type
- **Schibsted Grotesk** (400 / 500 / 700): UI and headings, sentence case, tracking -0.01em from 28 px up.
- **Source Serif 4**: body text of the research article.
- **IBM Plex Mono**: only timecodes and numbers, with tabular figures (`font-variant-numeric: tabular-nums`).
- All three are OFL, self-hosted with `next/font`.
- Scale: 14 / 16 / 20 / 28 / 44 / 64 px (64 only for the home H1).
- Labels are small, sentence-case text in the muted colour. Never uppercase with letter spacing.

### Layout
- A 12-column grid.
- Tool pages: max width 1280 px, asymmetric (controls 4 columns, report 8). Dense.
- Research: a 680 px text column; figures widen to 960 px; contents in a left rail on desktop. Airy.

### Components
- 4 px corners. 1 px lines separate things; boxes are the exception.
- Primary button: solid red, dark text. Secondary: plain text link. No pills, no dashed boxes.
- Timeline: one component (`Timeline`) used by home, /analyze and /compare. Props: frames, waveform,
  markers, duration window (0-5 s), playhead time, and an `onSeek` callback, so /compare can share one playhead.
- On phones the filmstrip scrolls inside its own strip, and the playhead still works (drag or tap).

## Motion (each one explains something)
- **Home:** the playhead moves in sync with the clip, and markers appear at their timestamps.
- **Report loads:** markers appear at their timestamps, the score counts up once, and bars grow once when
  they come into view.
- **Research:** figures animate once when they come into view.
- **Tool pages:** no scroll-jacking and no smooth-scroll library. UI transitions take 300 ms or less, ease-out.
- **Page changes:** a cross-fade (View Transitions API where the browser has it).
- `prefers-reduced-motion`: everything is shown in its final state.
- **Weak or small devices** (P4 rules, `lib/device.ts`): a poster image instead of the 3D phone.

## Copy rules
- Plain and specific. First person when it's me talking ("I trained ..."). Sentence case.
- No slogans and no two-beat headlines.
- No self-praise words: honest, powerful, seamless, unlock, supercharge.
- Every number comes from `site.json` and matches README / MODEL_CARD.
- Example reports and screenshots use made-up clips only, never a SnapUGC video.

## Banned (checked item by item before every release)
1. Black + acid-lime palette; dot-grid, halftone or dither backgrounds.
2. Huge condensed ALL-CAPS headlines; condensed serif body text.
3. Letter-spaced uppercase labels (nav, eyebrows, field labels, buttons).
4. Numbered eyebrows like "01 / THE PROBLEM"; the wordmark with a trailing dot.
5. Slogan or two-beat headlines ("Two edits. One opening wins.", "Honest numbers", "From pixels to a
   percentile", "Read this before you trust a number").
6. Rows of 3-4 big stat numbers with tiny labels under them.
7. Boxes everywhere: thin-border rounded cards, dashed dropzones, pill buttons.
8. Floating empty 3D phones, floating 3D cards.
9. Everything on one long scroll-jacked page.

## Kept as is
- The API client and types.
- `lib/compare.ts` and its tests.
- The `site.json` pipeline and the placeholder guard.
- The privacy note, rate limits and all tests.
- The 3D phone, but only in the home hero, playing a countdown clip made in the new palette (no lime, no dots).
