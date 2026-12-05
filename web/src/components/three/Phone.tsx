"use client";

import { RoundedBox } from "@react-three/drei";
import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import Studio from "./Studio";

/** Phone size in scene units (roughly a 9:19.5 modern phone). */
const PHONE = { w: 1, h: 2.06, d: 0.1, r: 0.12, bezel: 0.035 };

/** A rounded-rectangle plane whose UVs run 0..1 across it, so a video fills it edge to edge. */
function roundedScreen(w: number, h: number, r: number) {
  const s = new THREE.Shape();
  const x = -w / 2;
  const y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  const g = new THREE.ShapeGeometry(s, 12);
  const pos = g.attributes.position;
  const uv = new Float32Array(pos.count * 2);
  for (let i = 0; i < pos.count; i++) {
    uv[i * 2] = (pos.getX(i) - x) / w;
    uv[i * 2 + 1] = (pos.getY(i) - y) / h;
  }
  g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  return g;
}

/** The phone, showing a <video> element that the page owns (the hero's timeline follows the same one). */
function Phone({ video }: { video: HTMLVideoElement }) {
  const gl = useThree((s) => s.gl);
  const texture = useMemo(() => {
    const t = new THREE.VideoTexture(video);
    t.colorSpace = gl.outputColorSpace;
    return t;
  }, [video, gl]);
  const screen = useMemo(() => roundedScreen(PHONE.w - PHONE.bezel * 2, PHONE.h - PHONE.bezel * 2, PHONE.r - PHONE.bezel * 0.6), []);
  useEffect(
    () => () => {
      texture.dispose(); // free GPU memory when the canvas goes away
      screen.dispose();
    },
    [texture, screen],
  );
  return (
    <group>
      <RoundedBox args={[PHONE.w, PHONE.h, PHONE.d]} radius={PHONE.r} smoothness={6} bevelSegments={6}>
        <meshStandardMaterial color="#26282c" metalness={0.6} roughness={0.35} />
      </RoundedBox>
      <mesh geometry={screen} position={[0, 0, PHONE.d / 2 + 0.002]}>
        <meshBasicMaterial map={texture} toneMapped={false} />
      </mesh>
      <RoundedBox args={[0.26, 0.055, 0.01]} radius={0.027} smoothness={4} position={[0, PHONE.h / 2 - PHONE.bezel - 0.07, PHONE.d / 2 + 0.006]}>
        <meshBasicMaterial color="#0e0f10" />
      </RoundedBox>
    </group>
  );
}

/**
 * The hero scene: one phone, turned slightly, that follows the pointer a little. No scroll-driven
 * motion: the only thing that moves on its own is the clip on its screen.
 */
export default function PhoneScene({ video, still = false }: { video: HTMLVideoElement; still?: boolean }) {
  const ref = useRef<THREE.Group>(null);
  const { pointer } = useThree();
  useFrame((state, dt) => {
    const g = ref.current;
    if (!g) return;
    const float = still ? 0 : Math.sin(state.clock.elapsedTime * 0.7) * 0.03;
    g.rotation.y = THREE.MathUtils.damp(g.rotation.y, -0.32 + (still ? 0 : pointer.x * 0.15), 4, dt);
    g.rotation.x = THREE.MathUtils.damp(g.rotation.x, 0.06 - (still ? 0 : pointer.y * 0.08), 4, dt);
    g.position.y = float;
  });
  return (
    <>
      <Studio />
      <group ref={ref} rotation={[0.06, -0.32, 0.02]}>
        <Phone video={video} />
      </group>
    </>
  );
}
