"use client";

import { Canvas, type CanvasProps } from "@react-three/fiber";
import { useEffect, useRef, useState } from "react";

import { useIsMobile } from "@/lib/hooks";

type Props = CanvasProps & {
  className?: string;
  /** Wait until the browser is idle before creating the canvas (keeps the first paint fast). */
  idle?: boolean;
};

/**
 * A WebGL canvas that exists only while its section is near the screen.
 * - Mounts when within 300 px of the viewport; unmounts when it leaves. Unmounting disposes the
 *   renderer, geometries, materials and textures, so GPU memory is freed.
 * - Pixel ratio capped at 2 (1.5 on phones): sharper than that costs a lot and looks the same.
 */
export default function LazyCanvas({ className, idle = false, children, ...props }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [ready, setReady] = useState(!idle);
  const mobile = useIsMobile();

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setNear(e.isIntersecting), { rootMargin: "300px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!idle) return;
    const ric = window.requestIdleCallback ?? ((cb: () => void) => window.setTimeout(cb, 200));
    const id = ric(() => setReady(true), { timeout: 1200 });
    return () => (window.cancelIdleCallback ?? window.clearTimeout)(id);
  }, [idle]);

  return (
    <div ref={ref} className={className} aria-hidden="true">
      {near && ready && (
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
