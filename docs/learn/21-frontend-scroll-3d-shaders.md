# 21. The website: scroll animation, 3D and shaders

> **History note (6 Dec 2026):** this describes the FIRST website, one scroll-driven page. The redesign
> replaced it with separate pages and no scroll animation, GSAP, Lenis or shaders (see `docs/DESIGN.md`
> and `web/README.md`). The 3D ideas (react-three-fiber, a phone built in code, lazy loading) still apply.

The website (`web/`) is a Next.js app. Most of it is ordinary HTML and CSS. Three extra ideas make it feel
"alive": **scroll-driven animation**, **3D in the browser**, and **shaders**. Here is each one in plain words.

## 1. Scroll-driven animation (GSAP + ScrollTrigger + Lenis)

Normally an animation runs on a clock: "move this box over 1 second". A **scroll-driven** animation runs
on the scroll position instead: "when this section is 30% scrolled through, the box should be 30% of the
way there". Scroll down and it plays forwards; scroll up and it plays backwards.

- **GSAP** is the animation engine. A *tween* animates values from A to B. A *timeline* chains tweens,
  like a video editor's timeline.
- **ScrollTrigger** (a GSAP plugin) connects a timeline to the scroll position. `scrub: true` means "the
  timeline's progress IS the scroll progress". `pin`/`position: sticky` keeps a section on screen while
  you scroll through it, so a whole story can play in one place (the "How it works" section is pinned for
  about four screen heights).
- **Lenis** smooths the scrolling itself: instead of jumping by the mouse wheel's step, the page glides
  there. We drive Lenis from GSAP's clock (`gsap.ticker`) so the smooth scroll and the animations agree on
  every frame. Without that, they drift and you see jitter.

Example from `Hero.tsx`: a ScrollTrigger reports progress 0 → 1 while you scroll through the hero. We save
that number in a `ref`, and the 3D scene reads it every frame to turn and move the phone.

**Kinetic type**: the headline also reads the scroll *speed* (`getVelocity()`), and skews and blurs more
the faster you scroll. That is the "motion blur" effect.

## 2. 3D in the browser (Three.js + React Three Fiber)

**WebGL** lets a web page use the graphics card. **Three.js** makes WebGL usable: you build a *scene*
(objects, lights, a camera), and a *renderer* draws it ~60 times a second.

- A **mesh** = a *geometry* (the shape: corners/triangles) + a *material* (how its surface looks).
- Our phone is a `RoundedBox` geometry (a box with rounded edges) with a dark metallic material, plus a
  flat rectangle in front for the screen. No downloaded model.
- **React Three Fiber** lets us write Three.js scenes as React components (`<mesh>`, `<group>`), and
  `useFrame` runs a function on every frame, which is where movement happens.
- **Damping** (`THREE.MathUtils.damp`): instead of jumping to the target angle, move a fraction of the way
  each frame. It gives the soft, heavy motion and makes it independent of the frame rate.

### Keeping it fast (the 60 fps rules)

| Technique | What it does |
| --- | --- |
| Lazy loading (`next/dynamic`, `ssr: false`) | Three.js (~150 KB compressed) loads after the page, in its own file |
| `LazyCanvas` | A 3D canvas exists only while its section is near the screen; leaving unmounts it, which frees GPU memory (disposal) |
| Instancing (`instancedMesh`) | The arc of 56 phones is ONE draw call: one shape, drawn 56 times with different positions |
| Device pixel ratio capped at 2 (1.5 on phones) | Retina screens could ask for 3x the pixels; 2x looks the same and costs far less |
| Fewer particles and phones on mobile; no halftone shader there | Phones have weaker GPUs |
| Reduced motion | If the visitor's system asks for less motion: no smooth scrolling, no pinning, no letter animation; final states are shown directly |

## 3. Shaders (GLSL)

A **shader** is a tiny program that runs on the graphics card, in parallel for every pixel (or corner) at
once. It is written in GLSL, a small C-like language.

- The **vertex shader** runs per corner and decides *where* it is on screen.
- The **fragment shader** runs per pixel and decides its *colour*.
- **Uniforms** are values JavaScript sends each frame (time, scroll, "scan strength").

Our shaders (`src/components/three/shaders.ts`):

- **Halftone**: cut the screen into a grid of cells. In each cell draw a dot whose radius depends on
  brightness (bright → big dot). That is exactly how newspapers print photos with one ink. The test is
  `length(position in cell) < radius`.
- **Scan / light sweep**: a bright band whose height moves with time (`fract(time)` goes 0 → 1 and wraps),
  plus faint horizontal lines (`sin(y * 820)`), tinted with the accent colour. It runs while your job is
  being processed.
- **Rounded screen corners**: a "signed distance" to a rounded rectangle; pixels outside are thrown away
  (`discard`).
- **Particles**: each point drifts upward and wraps around (`mod`), drawn as a soft round dot.

## How the live app talks to the API

All requests go through one file, `src/lib/api.ts`, whose types mirror the Pydantic models in Python.
Upload → `job_id` → poll `GET /jobs/{id}` every 1.5 s → show the result. Your own video plays on the 3D
phone through a temporary browser URL (`URL.createObjectURL`); it never leaves your computer except for the
upload, and the server deletes it after processing.

## Questions you should be able to answer

1. What is the difference between a clock-driven and a scroll-driven ("scrubbed") animation?
2. Why does instancing make 56 phones cheap to draw, and when would it not help?
3. In the halftone shader, what decides the size of each dot?
