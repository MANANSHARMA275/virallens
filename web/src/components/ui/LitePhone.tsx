"use client";

/**
 * The light version of the 3D phone (phones and weak devices, see lib/device.ts): a CSS frame that plays
 * the visitor's OWN video (an object URL of their file, never anyone else's), with a scan line while the
 * job runs and an accent ring when it wins. No WebGL, no three.js download.
 */
export default function LitePhone({
  video,
  scan = false,
  glow = 0,
  lift = 0,
}: {
  video: string | null;
  scan?: boolean;
  glow?: number;
  lift?: number;
}) {
  return (
    <div
      className="lite-phone relative h-full max-h-full transition-transform duration-700"
      style={{
        transform: `translateY(${-lift * 18}px)`,
        boxShadow: glow > 0 ? `0 0 0 ${Math.round(2 + glow * 3)}px var(--color-accent)` : undefined,
      }}
    >
      {video ? (
        <video src={video} className="h-full w-full object-cover" muted loop autoPlay playsInline />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element -- a small static poster, no optimisation needed
        <img src="/media/hook-poster.jpg" alt="" className="h-full w-full object-cover opacity-60" loading="lazy" />
      )}
      {scan && <div className="lite-scan pointer-events-none absolute inset-x-0 h-1/4" />}
    </div>
  );
}
