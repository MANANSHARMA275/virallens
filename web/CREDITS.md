# Credits and licences (website)

Everything on the site is either made for this project or used under a free licence listed here.
No downloaded 3D models, images, videos, icons or sounds are used.

## Fonts

All three are self-hosted by `next/font/google` at build time (the browser never calls Google).

| Font | Used for | Licence | Source |
| --- | --- | --- | --- |
| Schibsted Grotesk (Schibsted) | interface and headings | SIL Open Font License 1.1 | https://fonts.google.com/specimen/Schibsted+Grotesk |
| Source Serif 4 (Adobe) | body text of the research pages | SIL Open Font License 1.1 | https://fonts.google.com/specimen/Source+Serif+4 |
| IBM Plex Mono (IBM) | numbers and timecodes | SIL Open Font License 1.1 | https://fonts.google.com/specimen/IBM+Plex+Mono |

The example clip generator (`scripts/make_hero_clip.py`) downloads Schibsted Grotesk and IBM Plex Mono from
the google/fonts GitHub repository (same OFL licence) to draw its frames.

## Assets made for this project

| Asset | How it was made |
| --- | --- |
| `public/media/countdown.mp4`, `countdown-poster.jpg` | A made-up 6-second "3, 2, 1, Go" countdown, drawn frame by frame and given beeps by `scripts/make_hero_clip.py` (Pillow + NumPy), encoded with ffmpeg. No dataset footage. |
| `src/data/example-report.json` | The real API's analysis of that made-up clip |
| The 3D phone | Built in code: drei `RoundedBox` body and notch, a rounded plane for the screen (`src/components/three/Phone.tsx`) |
| Studio lighting / reflections | drei `Lightformer` rectangles rendered into an environment map in the browser (no HDR file) |
| Timelines, filmstrips, waveforms | Made in your browser from your own video (`src/lib/media.ts`: video + canvas, Web Audio) |
| Charts and diagrams | HTML and CSS, drawn from `src/data/site.json` (exported from `results/`) |

## Open-source libraries

| Library | Licence |
| --- | --- |
| Next.js, React | MIT |
| Tailwind CSS | MIT |
| three.js, three-stdlib | MIT |
| @react-three/fiber, @react-three/drei | MIT |

## Data shown on the site

Only aggregate statistics and metrics computed in this project (`results/`). The SnapUGC videos and their
titles, descriptions and links never appear on the site. The dataset mirror has no stated licence, so the
project is for research and learning only (see `../MODEL_CARD.md`).
