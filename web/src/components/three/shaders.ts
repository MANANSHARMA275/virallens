/**
 * Hand-written GLSL shaders (tiny programs that run on the graphics card, once per pixel or point).
 *
 * vertex shader:   runs per corner of the shape; decides WHERE it is drawn
 * fragment shader: runs per pixel; decides WHAT COLOUR it gets
 * uniforms:        values we send from JavaScript every frame (time, scroll, scan strength ...)
 */

// ---------------------------------------------------------------------------
// The phone screen: video + optional halftone look + the scanning light sweep.
// ---------------------------------------------------------------------------
export const screenVertex = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

export const screenFragment = /* glsl */ `
  uniform sampler2D uMap;
  uniform float uHasMap;     // 1 when a video is attached
  uniform float uTime;
  uniform float uScan;       // 0 = off, 1 = full scanning effect
  uniform float uHalftone;   // 0 = plain video, 1 = halftone dots
  uniform float uGlow;       // brightens the screen (the compare winner)
  uniform vec3 uAccent;
  varying vec2 vUv;

  float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

  void main() {
    vec2 uv = vUv;
    vec3 col = uHasMap > 0.5 ? texture2D(uMap, uv).rgb : vec3(0.03);

    // Halftone: split the screen into a grid of cells; in each cell draw a dot whose size
    // follows the brightness underneath. Bright -> big dot, dark -> small dot.
    vec2 grid = uv * vec2(46.0, 82.0);
    vec2 cell = fract(grid) - 0.5;
    vec3 cellCol = uHasMap > 0.5 ? texture2D(uMap, (floor(grid) + 0.5) / vec2(46.0, 82.0)).rgb : vec3(0.0);
    float r = sqrt(luma(cellCol)) * 0.6;
    float dots = smoothstep(r, r - 0.09, length(cell));
    vec3 ink = vec3(0.04, 0.04, 0.045);
    vec3 paper = mix(vec3(0.92, 0.91, 0.88), uAccent, 0.18);
    col = mix(col, mix(ink, paper, dots), uHalftone);

    // Scan: a bright band sweeps down the screen, with fine scanlines and an accent tint.
    float y = fract(uTime * 0.42);
    float band = smoothstep(0.09, 0.0, abs(uv.y - (1.0 - y)));
    float trail = smoothstep(0.35, 0.0, (uv.y - (1.0 - y))) * step(1.0 - y, uv.y) * 0.25;
    float lines = 0.5 + 0.5 * sin(uv.y * 820.0);
    col *= mix(1.0, 0.72 + 0.28 * lines, uScan * 0.7);
    col += uAccent * (band + trail) * uScan;
    col = mix(col, col * vec3(0.9, 1.05, 0.7), uScan * 0.2);

    col *= 1.0 + uGlow * 0.35;
    gl_FragColor = vec4(col, 1.0);
    #include <colorspace_fragment>
  }
`;

// ---------------------------------------------------------------------------
// Halftone background: a full-screen grid of dots sized by drifting noise.
// ---------------------------------------------------------------------------
export const halftoneVertex = /* glsl */ `
  void main() { gl_Position = vec4(position.xy, 0.0, 1.0); } // already in screen space
`;

export const halftoneFragment = /* glsl */ `
  uniform float uTime;
  uniform float uScroll;
  uniform vec2 uRes;        // canvas size in pixels
  uniform float uCell;      // dot spacing in pixels
  uniform vec3 uAccent;

  // Value noise: smooth random hills, the classic building block of procedural textures.
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
  }

  void main() {
    vec2 cell = floor(gl_FragCoord.xy / uCell);
    vec2 local = fract(gl_FragCoord.xy / uCell) - 0.5;
    vec2 uv = cell * uCell / uRes;
    vec2 p = uv * vec2(uRes.x / uRes.y, 1.0);
    float n = 0.6 * noise(p * 2.2 + vec2(uTime * 0.04, -uScroll * 1.2))
            + 0.4 * noise(p * 5.0 - vec2(uTime * 0.03, uScroll * 0.6));
    // Fade towards the edges (a vignette), so the dots frame the phone.
    float d = length((uv - vec2(0.62, 0.5)) * vec2(uRes.x / uRes.y, 1.0));
    float v = smoothstep(1.05, 0.05, d) * n;
    float r = v * 0.5;
    float dotMask = smoothstep(r, r - 0.08, length(local));
    vec3 col = mix(vec3(0.925, 0.914, 0.886), uAccent, smoothstep(0.62, 0.9, n));
    gl_FragColor = vec4(col, dotMask * 0.2);
  }
`;

// ---------------------------------------------------------------------------
// Particles: soft round points drifting slowly upwards.
// ---------------------------------------------------------------------------
export const particlesVertex = /* glsl */ `
  attribute float aSeed;
  uniform float uTime;
  uniform float uPixelRatio;
  varying float vAlpha;
  void main() {
    vec3 p = position;
    p.y = mod(p.y + uTime * (0.05 + aSeed * 0.08) + 4.0, 8.0) - 4.0;   // wrap around vertically
    p.x += sin(uTime * 0.3 + aSeed * 12.0) * 0.08;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (2.0 + aSeed * 3.0) * uPixelRatio * (4.0 / -mv.z);  // smaller when far away
    vAlpha = 0.25 + 0.55 * aSeed;
  }
`;

export const particlesFragment = /* glsl */ `
  uniform vec3 uColor;
  varying float vAlpha;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    gl_FragColor = vec4(uColor, smoothstep(0.5, 0.0, d) * vAlpha);
  }
`;

// ---------------------------------------------------------------------------
// Glow: a soft additive halo behind a phone (cheap stand-in for a bloom pass).
// ---------------------------------------------------------------------------
export const glowFragment = /* glsl */ `
  uniform vec3 uColor;
  uniform float uStrength;
  varying vec2 vUv;
  void main() {
    vec2 q = (vUv - 0.5) * vec2(1.0, 0.55);
    float d = length(q);
    gl_FragColor = vec4(uColor, smoothstep(0.5, 0.0, d) * uStrength);
  }
`;
