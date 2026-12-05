# ViralLens website

A small video tool plus a research write-up (Next.js App Router, TypeScript, Tailwind CSS, React Three
Fiber + drei for the one 3D phone on the home page). The design brief is [docs/DESIGN.md](../docs/DESIGN.md).

```bash
pnpm install
pnpm dev                    # http://localhost:3000 (expects the API at http://localhost:8000)
NEXT_PUBLIC_API_URL=https://api.example.com pnpm build   # production build
pnpm lint && pnpm test && pnpm exec tsc --noEmit
```

Pages (`src/app/`): the tool pages on graphite in `(tool)/` (`/`, `/analyze`, `/compare`) and the reading
pages on paper in `(paper)/` (`/research`, `/about`, `/model-card`). Each group's `layout.tsx` picks the surface.

- `src/components/timeline/Timeline.tsx`: the first-5-seconds timeline (filmstrip, waveform, markers, playhead),
  used on every tool page. `src/lib/media.ts` makes its frames and waveform in the browser (video + canvas,
  Web Audio); `src/lib/moments.ts` turns API values into markers; `src/lib/playback.ts` holds the clocks.
- `src/components/report/`: the report (score band, reasons, tips, similar videos, small print).
- `src/components/tools/`: the Analyze and Compare tools. `src/lib/compare.ts`: the 12-point verdict.
- `src/components/research/`, `src/components/paper/`: the write-up, its figures, the Markdown model card.
- `src/lib/api.ts`: the only file that talks to the API (typed to match `src/virallens/serving/schemas.py`).
- `src/data/site.json` and `src/data/model-card.md`: every number shown on the site and a copy of
  MODEL_CARD.md, written by `uv run python -m virallens.serving.web_data` (repo root). Never edit by hand.
- `src/data/example-report.json`: the API's real analysis of the made-up countdown clip on the home page.
- `scripts/make_hero_clip.py`: draws that clip (`public/media/countdown.mp4`). `scripts/screenshots.js`:
  screenshots of every page and state.
- Credits and licences: [CREDITS.md](CREDITS.md).
