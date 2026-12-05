"use client";

import { RoundedBox, useTexture, useVideoTexture } from "@react-three/drei";
import { type ThreeElements, useFrame, useThree } from "@react-three/fiber";
import { Suspense, useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { glowFragment, screenFragment, screenVertex } from "./shaders";

export const ACCENT = new THREE.Color("#d4ff3a");
/** Phone size in scene units (roughly a 9:19.5 modern phone). */
export const PHONE = { w: 1, h: 2.06, d: 0.1, r: 0.12, bezel: 0.035 };

type PhoneProps = ThreeElements["group"] & {
  video?: string | null; // a URL (our own loop, or the visitor's own upload as an object URL)
  scan?: number; //         0..1: the scanning light sweep while a job runs
  halftone?: number; //     0..1: halftone look on the screen
  glow?: number; //         0..1: accent halo behind the phone (the compare winner)
  poster?: string; //       a still image: shown while the video loads, and instead of it when `still`
  still?: boolean; //       true for visitors who asked for reduced motion: show the poster, never play
};

/** Smoothly move a material's uniform towards a target (frame-rate independent). */
function damp(m: THREE.ShaderMaterial, name: string, target: number, dt: number, speed = 5) {
  const u = m.uniforms[name];
  u.value = THREE.MathUtils.damp(u.value, target, speed, dt);
}

function Screen({ texture, scan = 0, halftone = 0, glow = 0 }: {
  texture: THREE.Texture | null;
  scan?: number;
  halftone?: number;
  glow?: number;
}) {
  const sw = PHONE.w - PHONE.bezel * 2;
  const sh = PHONE.h - PHONE.bezel * 2;
  const uniforms = useMemo(
    () => ({
      uMap: { value: null as THREE.Texture | null },
      uHasMap: { value: 0 },
      uTime: { value: 0 },
      uScan: { value: 0 },
      uHalftone: { value: halftone },
      uGlow: { value: 0 },
      uAccent: { value: ACCENT.clone() },
      uSize: { value: new THREE.Vector2(sw, sh) },
      uRadius: { value: PHONE.r - PHONE.bezel * 0.6 },
    }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  // The initial uniforms go to the material once; after that we change them through the material
  // itself (material.uniforms), which is the object the GPU program actually reads.
  const material = useRef<THREE.ShaderMaterial>(null);
  useEffect(() => {
    const m = material.current;
    if (!m) return;
    m.uniforms.uMap.value = texture;
    m.uniforms.uHasMap.value = texture ? 1 : 0;
  }, [texture]);

  useFrame((_, dt) => {
    const m = material.current;
    if (!m) return;
    m.uniforms.uTime.value += dt;
    damp(m, "uScan", scan, dt, 4);
    damp(m, "uHalftone", halftone, dt, 3);
    damp(m, "uGlow", glow, dt, 3);
  });

  // The screen is a flat plane; the shader cuts its rounded corners (a "signed distance" test).
  const fragment = useMemo(
    () =>
      screenFragment
        .replace("varying vec2 vUv;", "varying vec2 vUv;\n  uniform vec2 uSize;\n  uniform float uRadius;")
        .replace(
          "vec2 uv = vUv;",
          `vec2 uv = vUv;
    vec2 q = abs((uv - 0.5) * uSize) - (uSize * 0.5 - uRadius);
    if (length(max(q, 0.0)) - uRadius > 0.0) discard;`,
        ),
    [],
  );

  return (
    <mesh position={[0, 0, PHONE.d / 2 + 0.002]}>
      <planeGeometry args={[sw, sh]} />
      <shaderMaterial ref={material} uniforms={uniforms} vertexShader={screenVertex} fragmentShader={fragment} toneMapped={false} />
    </mesh>
  );
}

function VideoScreen({ src, ...rest }: { src: string; scan?: number; halftone?: number; glow?: number }) {
  // drei creates a <video> element (muted, looping, inline) and wraps it as a texture.
  const texture = useVideoTexture(src, { muted: true, loop: true, start: true, playsInline: true });
  return <Screen texture={texture} {...rest} />;
}

function PosterScreen({ src, ...rest }: { src: string; scan?: number; halftone?: number; glow?: number }) {
  const gl = useThree((s) => s.gl);
  // Same colour handling as drei gives the video texture, so poster and video look identical.
  const texture = useTexture(src, (t) => {
    t.colorSpace = gl.outputColorSpace;
  });
  return <Screen texture={texture} {...rest} />;
}

function Glow({ strength }: { strength: number }) {
  const uniforms = useMemo(() => ({ uColor: { value: ACCENT.clone() }, uStrength: { value: 0 } }), []);
  const material = useRef<THREE.ShaderMaterial>(null);
  useFrame((_, dt) => material.current && damp(material.current, "uStrength", strength, dt, 3));
  return (
    <mesh position={[0, 0, -0.2]}>
      <planeGeometry args={[3.2, 4.4]} />
      <shaderMaterial
        ref={material}
        uniforms={uniforms}
        vertexShader={screenVertex}
        fragmentShader={glowFragment}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </mesh>
  );
}

export default function Phone({ video, poster, still = false, scan = 0, halftone = 0, glow = 0, ...group }: PhoneProps) {
  const screen = { scan, halftone, glow };
  const blank = <Screen texture={null} {...screen} />;
  const posterScreen = poster ? (
    <Suspense fallback={blank}>
      <PosterScreen src={poster} {...screen} />
    </Suspense>
  ) : (
    blank
  );
  return (
    <group {...group}>
      <Glow strength={glow * 0.55} />
      {/* Body: a rounded box in dark, slightly metallic material. */}
      <RoundedBox args={[PHONE.w, PHONE.h, PHONE.d]} radius={PHONE.r} smoothness={6} bevelSegments={6}>
        <meshStandardMaterial color="#1b1b1f" metalness={0.75} roughness={0.3} />
      </RoundedBox>
      {/* Camera notch */}
      <RoundedBox
        args={[0.26, 0.055, 0.01]}
        radius={0.027}
        smoothness={4}
        position={[0, PHONE.h / 2 - PHONE.bezel - 0.07, PHONE.d / 2 + 0.006]}
      >
        <meshBasicMaterial color="#050506" />
      </RoundedBox>
      {/* Reduced motion: the poster only, the video is never even loaded. Otherwise the poster shows
          while the video loads (instead of a blank screen). */}
      {video && !still ? (
        <Suspense fallback={posterScreen}>
          <VideoScreen src={video} {...screen} />
        </Suspense>
      ) : (
        posterScreen
      )}
    </group>
  );
}
