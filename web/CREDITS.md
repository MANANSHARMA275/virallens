# Credits and licences (website)

Everything on the site is either made for this project or used under a free licence listed here.
No downloaded 3D models, images, videos, icons or sounds are used.

## Fonts

All three are self-hosted by `next/font/google` at build time (the browser never calls Google).

| Font | Used for | Licence | Source |
| --- | --- | --- | --- |
| Anton (Vernon Adams) | giant display headlines | SIL Open Font License 1.1 | https://fonts.google.com/specimen/Anton |
| Instrument Serif (Instrument) | editorial text | SIL Open Font License 1.1 | https://fonts.google.com/specimen/Instrument+Serif |
| JetBrains Mono (JetBrains) | numbers, labels, data | SIL Open Font License 1.1 | https://fonts.google.com/specimen/JetBrains+Mono |

The hero clip generator (`scripts/make_hero_clip.py`) downloads Anton and JetBrains Mono from the
google/fonts GitHub repository (same OFL licence) to draw its frames.

## Assets made for this project

| Asset | How it was made |
| --- | --- |
| `public/media/hook-loop.mp4`, `hook-poster.jpg` | Drawn frame by frame by `scripts/make_hero_clip.py` (Pillow + NumPy), encoded with ffmpeg |
| The 3D phone | Built in code: drei `RoundedBox` body and notch, a plane for the screen (`src/components/three/Phone.tsx`) |
| Halftone, scan, particle and glow effects | Hand-written GLSL shaders (`src/components/three/shaders.ts`) |
| Studio lighting / reflections | drei `Lightformer` rectangles rendered into an environment map in the browser (no HDR file) |
| Charts and diagrams | Hand-written SVG, drawn from `src/data/site.json` (exported from `results/`) |

## Open-source libraries

| Library | Licence |
| --- | --- |
| Next.js, React | MIT |
| Tailwind CSS | MIT |
| three.js, three-stdlib | MIT |
| @react-three/fiber, @react-three/drei | MIT |
| GSAP (incl. ScrollTrigger) | GSAP Standard "No Charge" licence (free, including commercial use, since GSAP 3.13) |
| Lenis | MIT |
| Motion (formerly Framer Motion) | MIT |

## Data shown on the site

Only aggregate statistics and metrics computed in this project (`results/`). The SnapUGC videos and their
titles, descriptions and links never appear on the site. The dataset mirror has no stated licence, so the
project is for research and learning only (see `../MODEL_CARD.md`).
