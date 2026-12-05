"use client";

import { useFrame } from "@react-three/fiber";
import { type RefObject, useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { RoundedBoxGeometry } from "three-stdlib";

import { ACCENT, PHONE } from "./Phone";
import { mulberry32 } from "./random";
import Studio from "./Studio";

/**
 * "Many viewers swipe away in the first seconds": an arc of phones. As you scroll, most of them tumble
 * and fall away; the few that held attention stay and light up.
 *
 * Instancing: ONE geometry and ONE material drawn `count` times in a single draw call, each copy with
 * its own position/rotation/scale (a matrix) and colour. 60 separate meshes would be 60 draw calls.
 */
const KEEP_EVERY = 6; // roughly 1 in 6 phones "keeps the viewer"

export default function ArcScene({ progress, count, reduced }: {
  progress: RefObject<number>;
  count: number;
  reduced: boolean;
}) {
  const mesh = useRef<THREE.InstancedMesh>(null);
  const geometry = useMemo(() => new RoundedBoxGeometry(PHONE.w, PHONE.h, PHONE.d, 3, PHONE.r), []);
  useEffect(() => () => geometry.dispose(), [geometry]);

  // Fixed layout and a random "when do I fall" threshold for every phone.
  const phones = useMemo(() => {
    const rng = mulberry32(7);
    return Array.from({ length: count }, (_, i) => {
      const a = (i / (count - 1) - 0.5) * Math.PI * 1.1; // spread over ~200 degrees
      const row = i % 2;
      return {
        x: Math.sin(a) * 7.2,
        z: -Math.cos(a) * 4.2 - 1.5,
        y: row ? -1.25 : 1.25,
        ry: -a,
        keep: i % KEEP_EVERY === 3,
        start: 0.1 + rng() * 0.55,
        spin: (rng() - 0.5) * 4,
      };
    });
  }, [count]);

  const dummy = useMemo(() => new THREE.Object3D(), []);
  const dim = useMemo(() => new THREE.Color("#2a2a2f"), []);
  const color = useMemo(() => new THREE.Color(), []);
  const smooth = useRef(0);

  useFrame((state, dt) => {
    const m = mesh.current;
    if (!m) return;
    const target = reduced ? 1 : (progress.current ?? 0);
    smooth.current = THREE.MathUtils.damp(smooth.current, target, 5, dt);
    const p = smooth.current;
    const t = state.clock.elapsedTime;
    phones.forEach((ph, i) => {
      // f: 0 = still standing, 1 = gone. Each phone starts falling at its own moment.
      const f = ph.keep ? 0 : THREE.MathUtils.clamp((p - ph.start) * 3.2, 0, 1);
      const ease = f * f;
      dummy.position.set(ph.x, ph.y - ease * 7 + (reduced ? 0 : Math.sin(t + i) * 0.03), ph.z - ease * 2);
      dummy.rotation.set(ease * ph.spin, ph.ry + ease * ph.spin * 0.5, ease * ph.spin * 0.7);
      dummy.scale.setScalar(0.62 * (1 - ease * 0.85));
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
      // Kept phones light up in the accent colour as the others fall.
      color.copy(dim).lerp(ACCENT, ph.keep ? THREE.MathUtils.clamp((p - 0.35) * 2.5, 0, 1) : 0);
      m.setColorAt(i, color);
    });
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
  });

  return (
    <>
      <Studio />
      <instancedMesh ref={mesh} args={[geometry, undefined, count]}>
        <meshStandardMaterial metalness={0.5} roughness={0.35} />
      </instancedMesh>
    </>
  );
}
