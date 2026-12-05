"use client";

import { useFrame, useThree } from "@react-three/fiber";
import { type RefObject, useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import Phone, { ACCENT } from "./Phone";
import { mulberry32 } from "./random";
import { halftoneFragment, halftoneVertex, particlesFragment, particlesVertex } from "./shaders";
import Studio from "./Studio";

type Progress = RefObject<number>;

/** Full-screen halftone dots behind everything (drawn first, never hides anything). */
function HalftoneBackground({ progress }: { progress: Progress }) {
  const { size, viewport } = useThree();
  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uScroll: { value: 0 },
      uRes: { value: new THREE.Vector2() },
      uCell: { value: 9 },
      uAccent: { value: ACCENT.clone() },
    }),
    [],
  );
  const material = useRef<THREE.ShaderMaterial>(null);
  useFrame((_, dt) => {
    const u = material.current?.uniforms;
    if (!u) return;
    u.uTime.value += dt;
    u.uScroll.value = progress.current ?? 0;
    u.uRes.value.set(size.width * viewport.dpr, size.height * viewport.dpr);
    u.uCell.value = 9 * viewport.dpr;
  });
  return (
    <mesh frustumCulled={false} renderOrder={-1}>
      <planeGeometry args={[2, 2]} />
      <shaderMaterial
        ref={material}
        uniforms={uniforms}
        vertexShader={halftoneVertex}
        fragmentShader={halftoneFragment}
        transparent
        depthTest={false}
        depthWrite={false}
      />
    </mesh>
  );
}

function Particles({ count }: { count: number }) {
  const { viewport } = useThree();
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(count * 3);
    const seed = new Float32Array(count);
    const rand = mulberry32(42); // seeded: same particles every render (React wants renders to be pure)
    for (let i = 0; i < count; i++) {
      pos.set([(rand() - 0.5) * 12, (rand() - 0.5) * 8, -4 + rand() * 5], i * 3);
      seed[i] = rand();
    }
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
    return g;
  }, [count]);
  useEffect(() => () => geometry.dispose(), [geometry]); // free GPU memory when unmounted
  const uniforms = useMemo(
    () => ({ uTime: { value: 0 }, uPixelRatio: { value: 1 }, uColor: { value: new THREE.Color("#ece9e2") } }),
    [],
  );
  const material = useRef<THREE.ShaderMaterial>(null);
  useFrame((_, dt) => {
    const u = material.current?.uniforms;
    if (!u) return;
    u.uTime.value += dt;
    u.uPixelRatio.value = viewport.dpr;
  });
  return (
    <points geometry={geometry}>
      <shaderMaterial
        ref={material}
        uniforms={uniforms}
        vertexShader={particlesVertex}
        fragmentShader={particlesFragment}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}

function HeroPhone({ progress, reduced, mobile, halftone }: {
  progress: Progress;
  reduced: boolean;
  mobile: boolean;
  halftone: number;
}) {
  const ref = useRef<THREE.Group>(null);
  const { pointer } = useThree();
  useFrame((state, dt) => {
    const g = ref.current;
    if (!g) return;
    const p = reduced ? 0 : (progress.current ?? 0);
    const t = state.clock.elapsedTime;
    const float = reduced ? 0 : Math.sin(t * 0.8) * 0.06;
    // Scroll turns the phone almost all the way round and carries it across and up the screen.
    const target = {
      ry: -0.42 + p * Math.PI * 1.15 + (reduced ? 0 : pointer.x * 0.22),
      rx: 0.1 - p * 0.35 - (reduced ? 0 : pointer.y * 0.1),
      rz: 0.06 - p * 0.18,
      x: (mobile ? 0 : 1.45) - p * (mobile ? 0 : 2.6),
      // Mobile: the headline fills the lower half, so the phone sits in the empty top part.
      y: (mobile ? 0.95 : -0.05) + p * 0.9 + float,
      z: p * 1.1,
    };
    const k = 4;
    g.rotation.y = THREE.MathUtils.damp(g.rotation.y, target.ry, k, dt);
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, target.rx, k, dt);
    g.rotation.z = THREE.MathUtils.damp(g.rotation.z, target.rz, k, dt);
    g.position.x = THREE.MathUtils.damp(g.position.x, target.x, k, dt);
    g.position.y = THREE.MathUtils.damp(g.position.y, target.y, k, dt);
    g.position.z = THREE.MathUtils.damp(g.position.z, target.z, k, dt);
  });
  return (
    <group ref={ref} scale={mobile ? 0.6 : 1}>
      <Phone video="/media/hook-loop.mp4" poster="/media/hook-poster.jpg" still={reduced} halftone={halftone} />
    </group>
  );
}

export default function HeroScene({ progress, reduced, mobile, halftone }: {
  progress: Progress;
  reduced: boolean;
  mobile: boolean;
  halftone: number;
}) {
  return (
    <>
      <Studio />
      {!mobile && <HalftoneBackground progress={progress} />}
      <Particles count={mobile ? 90 : 320} />
      <HeroPhone progress={progress} reduced={reduced} mobile={mobile} halftone={halftone} />
    </>
  );
}
