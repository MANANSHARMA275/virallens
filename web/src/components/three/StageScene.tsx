"use client";

import { useFrame } from "@react-three/fiber";
import { useRef } from "react";
import * as THREE from "three";

import Phone from "./Phone";
import Studio from "./Studio";

export interface StagePhone {
  video: string | null; // object URL of the visitor's own file (never anyone else's video)
  scan: boolean; //        job running: sweep the scan light
  lift: number; //         compare: the winner rises (1), the other stays (0)
  glow: number; //         compare winner / finished analysis
}

function Slot({ phone, x, reduced, index }: { phone: StagePhone; x: number; reduced: boolean; index: number }) {
  const ref = useRef<THREE.Group>(null);
  useFrame((state, dt) => {
    const g = ref.current;
    if (!g) return;
    const t = state.clock.elapsedTime + index * 1.3;
    const idle = reduced ? 0 : Math.sin(t * 0.9) * 0.05;
    g.position.y = THREE.MathUtils.damp(g.position.y, phone.lift * 0.45 + idle, 3, dt);
    // While scanning the phone turns to face you; otherwise a gentle three-quarter view.
    const ry = phone.scan ? 0 : (x === 0 ? -0.35 : -Math.sign(x) * 0.28) + (reduced ? 0 : Math.sin(t * 0.5) * 0.08);
    g.rotation.y = THREE.MathUtils.damp(g.rotation.y, ry, 3, dt);
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, phone.scan ? 0 : 0.06, 3, dt);
  });
  return (
    <group ref={ref} position={[x, 0, 0]}>
      <Phone video={phone.video} scan={phone.scan ? 1 : 0} glow={phone.glow} halftone={phone.video ? 0 : 0.0} />
    </group>
  );
}

export default function StageScene({ phones, reduced }: { phones: StagePhone[]; reduced: boolean }) {
  const xs = phones.length === 1 ? [0] : [-0.95, 0.95];
  return (
    <>
      <Studio />
      {phones.map((p, i) => (
        <Slot key={i} phone={p} x={xs[i]} reduced={reduced} index={i} />
      ))}
    </>
  );
}
