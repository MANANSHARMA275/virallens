"use client";

import { Environment, Lightformer } from "@react-three/drei";

/**
 * Lighting for the phones. The reflections come from a tiny environment we build ourselves out of
 * glowing rectangles ("lightformers"), like softboxes in a photo studio: no downloaded HDR image.
 */
export default function Studio() {
  return (
    <>
      <ambientLight intensity={0.35} />
      <directionalLight position={[3, 4, 5]} intensity={1.4} />
      <Environment resolution={128} frames={1}>
        <Lightformer form="rect" intensity={3} position={[0, 3, 4]} scale={[6, 1.2, 1]} />
        <Lightformer form="rect" intensity={1.5} position={[-4, 0, 2]} rotation-y={Math.PI / 2} scale={[4, 6, 1]} />
        <Lightformer form="rect" intensity={2} color="#d4ff3a" position={[4, -1, 1]} rotation-y={-Math.PI / 2} scale={[2, 6, 1]} />
      </Environment>
    </>
  );
}
