# ViralLens website

The public face of ViralLens: a scroll-driven, animated single page (Next.js App Router, TypeScript,
Tailwind CSS, React Three Fiber + drei, GSAP ScrollTrigger, Lenis, Motion, custom GLSL shaders).

```bash
pnpm install
pnpm dev                    # http://localhost:3000 (expects the API at http://localhost:8000)
NEXT_PUBLIC_API_URL=https://api.example.com pnpm build   # production build
pnpm lint && pnpm exec tsc --noEmit
```

- `src/app/page.tsx`: the sections in order (hero, problem, how it works, data, analyze, compare, results, footer).
- `src/lib/api.ts`: the only file that talks to the API (typed to match `src/virallens/serving/schemas.py`).
- `src/components/three/`: the 3D phone, scenes and shaders (`shaders.ts`).
- `src/data/site.json`: every number shown on the page, generated from `results/` by
  `uv run python -m virallens.serving.web_data` (repo root). Never edit by hand.
- `scripts/make_hero_clip.py`: draws the hero phone's looping clip.
- Credits and licences: [CREDITS.md](CREDITS.md). How it works: `docs/learn/21-frontend-scroll-3d-shaders.md`.
