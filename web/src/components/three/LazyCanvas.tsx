"use client";

import type { CanvasProps } from "@react-three/fiber";
import dynamic from "next/dynamic";
import { type ReactNode, useEffect, useRef, useState } from "react";

import { useLiteMode } from "@/lib/device";
import { useIsMobile } from "@/lib/hooks";

// three.js + react-three-fiber are the biggest JavaScript on the page. Importing `Canvas` normally put
// them in the first bundle every visitor runs; loaded like this they are fetched only when a canvas is
// actually about to be shown (desktop, near the screen, browser idle).
const Canvas = dynamic(() => import("@react-three/fiber").then((m) => m.Canvas), { ssr: false });

type Props = CanvasProps & {
  className?: string;
  /** Wait until the browser is idle before creating the canvas (keeps the first paint fast). */
  idle?: boolean;
  /** What light devices see instead of the 3D scene (see lib/device.ts). Nothing if not given. */
  fallback?: ReactNode;
};

/**
 * A WebGL canvas that exists only while its section is near the screen, and only on capable devices.
 * - Light devices (phones, Save-Data, <= 4 GB memory, <= 4 cores, reduced motion) get `fallback`.
 * - Mounts when within 300 px of the viewport and the browser is idle; unmounts when it leaves.
 *   Unmounting disposes the renderer, geometries, materials and textures, so GPU memory is freed.
 * - Pixel ratio capped at 2: sharper than that costs a lot and looks the same.
 */
export default function LazyCanvas({ className, idle = true, fallback = null, children, ...props }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [ready, setReady] = useState(!idle);
  const lite = useLiteMode();
  const mobile = useIsMobile();

  useEffect(() => {
    const el = ref.current;
    if (!el || lite !== false) return;
    const io = new IntersectionObserver(([e]) => setNear(e.isIntersecting), { rootMargin: "300px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [lite]);

  useEffect(() => {
    if (!idle || lite !== false) return;
    const ric = window.requestIdleCallback ?? ((cb: () => void) => window.setTimeout(cb, 200));
    const id = ric(() => setReady(true), { timeout: 2000 });
    return () => (window.cancelIdleCallback ?? window.clearTimeout)(id);
  }, [idle, lite]);

  if (lite) return <div className={className}>{fallback}</div>;
  return (
    <div ref={ref} className={className} aria-hidden="true">
      {lite === false && near && ready && (
        <Canvas
          dpr={[1, mobile ? 1.5 : 2]}
          gl={{ antialias: !mobile, alpha: true, powerPreference: "high-performance" }}
          camera={{ position: [0, 0, 6], fov: 35 }}
          {...props}
        >
          {children}
        </Canvas>
      )}
    </div>
  );
}
